import json
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import User
from ingredients.models import Ingredient, IngredientGroup
from inventory.models import InventoryItem

from .models import EMBEDDING_DIMENSIONS, Recipe, RecipeIngredient, RecipeLike
from .services import (
    EmbeddingError,
    RecipeApiCodeError,
    RecipeApiError,
    RecipeSplitError,
    SplitIngredient,
    build_embedding_text,
    build_group_map,
    build_steps,
    clean_step_text,
    embed_text,
    fetch_recipe_page,
    read_page,
    save_recipe_ingredients,
    to_https,
    update_recommendable,
)


# 테스트용 레시피 생성
def create_recipe(source, source_recipe_id, name="두부조림"):
    return Recipe.objects.create(
        source=source,
        source_recipe_id=source_recipe_id,
        recipe_name=name,
        is_recommendable=False,
    )


# 테스트용 COOKRCP01 한 행
def make_row(seq, name="두부조림"):
    return {
        "RCP_SEQ": seq,
        "RCP_NM": name,
        "RCP_WAY2": "끓이기",
        "RCP_PAT2": "반찬",
        "ATT_FILE_NO_MAIN": "http://www.foodsafetykorea.go.kr/main.png",
        "RCP_NA_TIP": "",
        "MANUAL01": "1. 두부를 썬다.a",
        "MANUAL_IMG01": "",
    }


# 테스트용 정상 응답
def make_page(total_count, rows):
    return {
        "COOKRCP01": {
            "total_count": str(total_count),
            "RESULT": {
                "CODE": "INFO-000",
                "MSG": "정상처리되었습니다.",
            },
            "row": rows,
        }
    }


# 레시피 중복 방지 규칙
class RecipeConstraintTests(TestCase):
    def test_public_duplicate_source_id_fails(self):
        create_recipe("public", "28")

        # 실패한 INSERT 뒤에도 테스트가 이어지도록 atomic으로 감쌈
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                create_recipe("public", "28", name="다른 이름")

    def test_user_recipes_without_source_id_allowed(self):
        create_recipe("user", None)
        create_recipe("user", None, name="계란말이")

        self.assertEqual(Recipe.objects.filter(source="user").count(), 2)


# 조리 단계 문장 정리
class CleanStepTextTests(TestCase):
    def test_removes_number_and_trailing_letter(self):
        text = clean_step_text("1. 손질된 새우를 끓는 물에 데쳐 건진다.a")

        self.assertEqual(text, "손질된 새우를 끓는 물에 데쳐 건진다.")

    def test_newline_becomes_space(self):
        text = clean_step_text("2. 당근, 호박, 표고버섯, 양파는\n입자있게 다진다.")

        self.assertEqual(text, "당근, 호박, 표고버섯, 양파는 입자있게 다진다.")

    def test_keeps_unit_at_end(self):
        text = clean_step_text("3. 소금 5g")

        self.assertEqual(text, "소금 5g")


# 조리 단계 배열 만들기
class BuildStepsTests(TestCase):
    def test_skips_empty_steps_and_renumbers(self):
        row = {
            "MANUAL01": "",
            "MANUAL02": "2. 두부를 썬다.",
            "MANUAL_IMG02": "http://www.foodsafetykorea.go.kr/a.png",
            "MANUAL03": "3. 냄비에 담는다.",
            "MANUAL_IMG03": "",
        }

        steps = build_steps(row)

        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0]["order"], 1)
        self.assertEqual(steps[0]["text"], "두부를 썬다.")
        self.assertEqual(steps[0]["image_url"], "https://www.foodsafetykorea.go.kr/a.png")
        self.assertEqual(steps[1]["order"], 2)
        self.assertIsNone(steps[1]["image_url"])


# 이미지 주소 https 변환
class ToHttpsTests(TestCase):
    def test_keeps_https_and_empty_is_none(self):
        self.assertEqual(to_https("https://a.kr/b.png"), "https://a.kr/b.png")
        self.assertIsNone(to_https(""))


# 응답 읽기 (개수 확인, 에러 코드)
class ReadPageTests(TestCase):
    def test_short_page_raises(self):
        data = make_page(1156, [make_row("1")])

        with self.assertRaises(RecipeApiError):
            read_page(data, 1, 1000)

    def test_last_page_expects_remaining_rows(self):
        rows = [make_row("1"), make_row("2")]

        total_count, result = read_page(make_page(1002, rows), 1001, 2000)

        self.assertEqual(total_count, 1002)
        self.assertEqual(len(result), 2)

    def test_error_code_raises(self):
        data = {
            "COOKRCP01": {
                "total_count": "",
                "RESULT": {
                    "CODE": "INFO-100",
                    "MSG": "인증키가 유효하지 않습니다.",
                },
            }
        }

        with self.assertRaises(RecipeApiError):
            read_page(data, 1, 1000)


# 재시도
class FetchRecipePageTests(TestCase):
    @patch("recipes.services.time.sleep")
    @patch("recipes.services.request_json")
    def test_retries_short_page(self, mock_request, mock_sleep):
        short_page = make_page(2, [make_row("1")])
        full_page = make_page(2, [make_row("1"), make_row("2")])
        mock_request.side_effect = [short_page, full_page]

        total_count, rows = fetch_recipe_page("test-key", 1, 1000)

        self.assertEqual(len(rows), 2)
        self.assertEqual(mock_request.call_count, 2)

    @patch("recipes.services.time.sleep")
    @patch("recipes.services.request_json")
    def test_error_code_is_not_retried(self, mock_request, mock_sleep):
        mock_request.return_value = {
            "COOKRCP01": {
                "RESULT": {
                    "CODE": "INFO-100",
                    "MSG": "인증키가 유효하지 않습니다.",
                },
            }
        }

        with self.assertRaises(RecipeApiCodeError):
            fetch_recipe_page("test-key", 1, 1000)

        self.assertEqual(mock_request.call_count, 1)


# import_recipes 명령
@override_settings(FOODSAFETY_API_KEY="test-key")
class ImportRecipesTests(TestCase):
    def run_command(self):
        out = StringIO()
        call_command("import_recipes", stdout=out)
        return out.getvalue()

    @patch("recipes.management.commands.import_recipes.fetch_recipe_page")
    def test_second_run_creates_nothing(self, mock_fetch):
        mock_fetch.return_value = (2, [make_row("1"), make_row("2")])

        self.run_command()
        output = self.run_command()

        self.assertEqual(Recipe.objects.count(), 2)
        self.assertIn("신규 0건", output)
        self.assertIn("변경 없음 2건", output)

    @patch("recipes.management.commands.import_recipes.fetch_recipe_page")
    def test_update_keeps_is_recommendable(self, mock_fetch):
        mock_fetch.return_value = (1, [make_row("1")])
        self.run_command()
        Recipe.objects.update(is_recommendable=False)

        mock_fetch.return_value = (1, [make_row("1", name="두부 간장조림")])
        output = self.run_command()

        recipe = Recipe.objects.get(source_recipe_id="1")
        self.assertEqual(recipe.recipe_name, "두부 간장조림")
        self.assertFalse(recipe.is_recommendable)
        self.assertIn("갱신 1건", output)

    @patch("recipes.management.commands.import_recipes.fetch_recipe_page")
    def test_failure_keeps_saved_page(self, mock_fetch):
        first_rows = []
        for number in range(1, 1001):
            first_rows.append(make_row(str(number)))
        mock_fetch.side_effect = [(1500, first_rows), RecipeApiError("실패")]

        with self.assertRaises(CommandError):
            self.run_command()

        self.assertEqual(Recipe.objects.count(), 1000)


# 테스트용 LLM 분리 결과 한 줄
def make_split(name, group_name="", is_seasoning=False):
    return SplitIngredient(
        section="",
        raw_text=f"{name} 10g",
        ingredient_name=name,
        amount_text="10g",
        group_name=group_name,
        is_seasoning=is_seasoning,
    )


# 테스트용 재료 그룹 (채소 1개, 양념 1개)
def create_groups():
    IngredientGroup.objects.create(group_name="양파", category="채소·과일")
    IngredientGroup.objects.create(group_name="참기름", category="음료·소스·양념")


# 재료 저장
class SaveRecipeIngredientsTests(TestCase):
    def setUp(self):
        create_groups()
        self.recipe = create_recipe(Recipe.Source.PUBLIC, "1")
        self.group_map = build_group_map()

    def save(self, rows):
        save_recipe_ingredients(self.recipe, rows, self.group_map)
        return list(self.recipe.ingredients.all())

    def test_unknown_group_name_becomes_null(self):
        items = self.save([make_split("멍게살", group_name="없는그룹")])

        self.assertIsNone(items[0].group)

    def test_empty_group_is_filled_when_name_matches(self):
        items = self.save([make_split("참기름")])

        self.assertEqual(items[0].group.group_name, "참기름")

    def test_seasoning_follows_group_category(self):
        rows = [
            make_split("간 양파", group_name="양파", is_seasoning=True),
            make_split("참기름", group_name="참기름", is_seasoning=False),
            make_split("유자청", is_seasoning=True),
        ]

        items = self.save(rows)

        # 그룹이 있으면 분류로, 없으면 LLM 판단으로
        self.assertFalse(items[0].is_seasoning)
        self.assertTrue(items[1].is_seasoning)
        self.assertTrue(items[2].is_seasoning)

    def test_second_save_replaces_rows(self):
        self.save([make_split("양파"), make_split("참기름")])
        items = self.save([make_split("양파")])

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].sort_order, 1)


# 추천 후보 판정
class UpdateRecommendableTests(TestCase):
    def setUp(self):
        create_groups()
        self.recipe = create_recipe(Recipe.Source.PUBLIC, "1")
        self.group_map = build_group_map()

    def judge(self, rows):
        save_recipe_ingredients(self.recipe, rows, self.group_map)
        update_recommendable(self.recipe)
        self.recipe.refresh_from_db()
        return self.recipe.is_recommendable

    def test_half_unmatched_is_excluded(self):
        self.assertFalse(self.judge([make_split("양파"), make_split("멍게살")]))

    def test_water_and_seasoning_are_not_counted(self):
        rows = [
            make_split("양파"),
            make_split("물"),
            make_split("유자청", is_seasoning=True),
        ]

        self.assertTrue(self.judge(rows))

    def test_no_main_ingredient_is_excluded(self):
        self.assertFalse(self.judge([make_split("참기름")]))


# split_recipe_ingredients 명령
@override_settings(LLM_API_KEY="test-key")
@patch("recipes.management.commands.split_recipe_ingredients.split_recipe_text")
class SplitRecipeIngredientsTests(TestCase):
    def setUp(self):
        create_groups()
        self.recipe = create_recipe(Recipe.Source.PUBLIC, "1")
        self.recipe.raw_payload = {
            "RCP_PARTS_DTLS": "양파 10g",
        }
        self.recipe.save()

    def run_command(self, *args):
        out = StringIO()
        call_command("split_recipe_ingredients", *args, stdout=out, stderr=StringIO())
        return out.getvalue()

    def test_second_run_skips_split_recipe(self, mock_split):
        mock_split.return_value = [make_split("양파")]

        self.run_command()
        output = self.run_command()

        self.assertEqual(mock_split.call_count, 1)
        self.assertEqual(RecipeIngredient.objects.count(), 1)
        self.assertIn("건너뜀 1건", output)

    def test_edited_recipe_is_kept_even_with_force(self, mock_split):
        mock_split.return_value = [make_split("양파")]
        self.run_command()
        RecipeIngredient.objects.update(match_source=RecipeIngredient.MatchSource.MANUAL)

        output = self.run_command("--force")

        self.assertEqual(mock_split.call_count, 1)
        self.assertIn("관리자 수정 보존 1건", output)

    def test_failure_continues_to_next_recipe(self, mock_split):
        create_recipe(Recipe.Source.PUBLIC, "2")
        Recipe.objects.update(raw_payload=self.recipe.raw_payload)
        mock_split.side_effect = [RecipeSplitError("실패"), [make_split("양파")]]

        output = self.run_command()

        self.assertIn("재료 분리 1건", output)
        self.assertIn("실패 1건", output)
        self.assertIn("추천 후보 제외 1건", output)

    def test_recipe_without_text_is_excluded(self, mock_split):
        Recipe.objects.update(raw_payload={}, is_recommendable=True)

        output = self.run_command()

        self.assertEqual(mock_split.call_count, 0)
        self.assertIn("원문 없음 1건", output)
        self.assertIn("추천 후보 제외 1건", output)

    @override_settings(LLM_API_KEY="")
    def test_missing_key_raises(self, mock_split):
        with self.assertRaises(CommandError):
            self.run_command()


# 테스트용 레시피 재료
def create_recipe_ingredient(recipe, name, sort_order):
    return RecipeIngredient.objects.create(
        recipe=recipe,
        raw_text=f"{name} 10g",
        ingredient_name=name,
        match_source=RecipeIngredient.MatchSource.LLM,
        sort_order=sort_order,
    )


# 나중에 추가한 재료 그룹에 레시피 재료 연결
class LinkRecipeGroupsTests(TestCase):
    def setUp(self):
        call_command("seed_reference", stdout=StringIO())
        self.recipe = create_recipe(Recipe.Source.PUBLIC, "1")

    def run_command(self, *args):
        out = StringIO()
        call_command("link_recipe_groups", *args, stdout=out)
        return out.getvalue()

    def test_links_same_name_and_other_name(self):
        same = create_recipe_ingredient(self.recipe, "어묵", 1)
        other = create_recipe_ingredient(self.recipe, "슬라이스햄", 2)
        seasoning = create_recipe_ingredient(self.recipe, "까나리액젓", 3)
        unknown = create_recipe_ingredient(self.recipe, "물", 4)

        self.run_command()

        for item in [same, other, seasoning, unknown]:
            item.refresh_from_db()
        self.assertEqual(same.group.group_name, "어묵")
        self.assertEqual(other.group.group_name, "햄")
        self.assertEqual(seasoning.group.group_name, "액젓")
        self.assertTrue(seasoning.is_seasoning)
        self.assertIsNone(unknown.group)
        self.recipe.refresh_from_db()
        self.assertTrue(self.recipe.is_recommendable)

    def test_moves_corn_syrup_out_of_oligosaccharide_group(self):
        old_group = IngredientGroup.objects.get(group_name="올리고당")
        syrup = create_recipe_ingredient(self.recipe, "물엿", 1)
        oligo = create_recipe_ingredient(self.recipe, "올리고당", 2)
        edited = create_recipe_ingredient(self.recipe, "물엿", 3)
        for item in [syrup, oligo, edited]:
            item.group = old_group
            item.save()
        edited.match_source = RecipeIngredient.MatchSource.MANUAL
        edited.save()

        self.run_command()

        for item in [syrup, oligo, edited]:
            item.refresh_from_db()
        self.assertEqual(syrup.group.group_name, "물엿")
        self.assertEqual(oligo.group.group_name, "올리고당")
        self.assertEqual(edited.group.group_name, "올리고당")
        self.assertIn("재료 0줄 연결", self.run_command())

    def test_second_run_changes_nothing(self):
        create_recipe_ingredient(self.recipe, "어묵", 1)
        self.run_command()

        self.assertIn("재료 0줄 연결", self.run_command())

    def test_keeps_linked_manual_and_user_rows(self):
        linked = create_recipe_ingredient(self.recipe, "바게트", 1)
        linked.group = IngredientGroup.objects.get(group_name="식빵")
        linked.save()
        manual = create_recipe_ingredient(self.recipe, "햄", 2)
        manual.match_source = RecipeIngredient.MatchSource.MANUAL
        manual.save()
        shared = create_recipe(Recipe.Source.USER, None)
        user_row = create_recipe_ingredient(shared, "햄", 1)

        self.run_command()

        for item in [linked, manual, user_row]:
            item.refresh_from_db()
        self.assertEqual(linked.group.group_name, "식빵")
        self.assertIsNone(manual.group)
        self.assertIsNone(user_row.group)

    def test_dry_run_saves_nothing(self):
        item = create_recipe_ingredient(self.recipe, "어묵", 1)

        self.assertIn("재료 1줄 연결", self.run_command("--dry-run"))

        item.refresh_from_db()
        self.assertIsNone(item.group)

    def test_missing_group_raises(self):
        Ingredient.objects.filter(ingredient_name="햄").delete()
        IngredientGroup.objects.filter(group_name="햄").delete()

        with self.assertRaises(CommandError):
            self.run_command()


# 임베딩할 글
class BuildEmbeddingTextTests(TestCase):
    def test_joins_name_dish_type_and_ingredients(self):
        recipe = create_recipe(Recipe.Source.PUBLIC, "1")
        recipe.dish_type = "반찬"
        create_recipe_ingredient(recipe, "양파", 2)
        create_recipe_ingredient(recipe, "두부", 1)

        self.assertEqual(build_embedding_text(recipe), "두부조림 / 반찬 / 두부, 양파")

    def test_empty_parts_are_left_out(self):
        recipe = create_recipe(Recipe.Source.PUBLIC, "1")

        self.assertEqual(build_embedding_text(recipe), "두부조림")


# 임베딩 호출 (실제로 부르지 않고 가짜 응답을 씀)
@override_settings(EMBEDDING_API_KEY="test-key", EMBEDDING_BASE_URL="https://example.com/v1beta")
@patch("recipes.services.urlopen")
class EmbedTextTests(TestCase):
    def set_response(self, mock_urlopen, size):
        data = {
            "embedding": {
                "values": [0.1] * size,
            }
        }
        response = mock_urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(data).encode("utf-8")

    def test_returns_values(self, mock_urlopen):
        self.set_response(mock_urlopen, EMBEDDING_DIMENSIONS)

        values = embed_text("두부조림")

        self.assertEqual(len(values), EMBEDDING_DIMENSIONS)
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://example.com/v1beta/models/gemini-embedding-2:embedContent",
        )

    def test_wrong_dimensions_raises(self, mock_urlopen):
        self.set_response(mock_urlopen, 10)

        with self.assertRaises(EmbeddingError):
            embed_text("두부조림")

    def test_connection_error_raises(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError()

        with self.assertRaises(EmbeddingError):
            embed_text("두부조림")

    @override_settings(EMBEDDING_API_KEY="")
    def test_missing_key_raises_without_call(self, mock_urlopen):
        with self.assertRaises(EmbeddingError):
            embed_text("두부조림")

        self.assertEqual(mock_urlopen.call_count, 0)


# embed_recipes 명령
@override_settings(EMBEDDING_API_KEY="test-key", EMBEDDING_BASE_URL="https://example.com/v1beta")
@patch("recipes.services.time.sleep")
@patch("recipes.services.embed_text")
class EmbedRecipesTests(TestCase):
    def setUp(self):
        self.vector = [0.1] * EMBEDDING_DIMENSIONS
        self.first = create_recipe(Recipe.Source.PUBLIC, "1")
        self.second = create_recipe(Recipe.Source.PUBLIC, "2", name="김치찌개")

    def run_command(self):
        out = StringIO()
        call_command("embed_recipes", stdout=out)
        return out.getvalue()

    def test_second_run_skips_embedded_recipes(self, mock_embed, mock_sleep):
        mock_embed.return_value = self.vector

        self.run_command()
        output = self.run_command()

        self.assertEqual(mock_embed.call_count, 2)
        self.assertIn("임베딩 0건, 건너뜀 2건", output)

    def test_only_changed_recipe_is_embedded_again(self, mock_embed, mock_sleep):
        mock_embed.return_value = self.vector
        self.run_command()
        create_recipe_ingredient(self.first, "두부", 1)

        output = self.run_command()

        mock_embed.assert_called_with("두부조림 / 두부")
        self.assertIn("임베딩 1건, 건너뜀 1건", output)

    def test_other_model_is_embedded_again(self, mock_embed, mock_sleep):
        mock_embed.return_value = self.vector
        self.run_command()
        Recipe.objects.filter(pk=self.first.pk).update(embedding_model="old-model")

        output = self.run_command()

        self.assertIn("임베딩 1건, 건너뜀 1건", output)

    def test_failure_stops_and_keeps_saved(self, mock_embed, mock_sleep):
        # 첫 레시피는 성공, 두 번째는 다섯 번 모두 실패
        mock_embed.side_effect = [self.vector] + [EmbeddingError("실패")] * 5

        with self.assertRaises(CommandError):
            self.run_command()

        self.assertEqual(mock_embed.call_count, 6)
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.assertIsNotNone(self.first.embedding)
        self.assertIsNone(self.second.embedding)

    @override_settings(EMBEDDING_API_KEY="")
    def test_missing_key_raises(self, mock_embed, mock_sleep):
        with self.assertRaises(CommandError):
            self.run_command()

        self.assertEqual(mock_embed.call_count, 0)


# 테스트용 레시피 재료 한 줄 (그룹·양념 여부까지 지정)
def add_ingredient(recipe, name, group=None, is_seasoning=False):
    return RecipeIngredient.objects.create(
        recipe=recipe,
        group=group,
        raw_text=name,
        ingredient_name=name,
        is_seasoning=is_seasoning,
        match_source="llm",
        sort_order=recipe.ingredients.count() + 1,
    )


# 테스트용 재고 한 건
def add_stock(user, group, status="active"):
    ingredient = Ingredient.objects.create(
        group=group,
        ingredient_name=f"{group.group_name} {user.nickname}",
    )
    return InventoryItem.objects.create(
        user=user,
        ingredient=ingredient,
        purchase_date=date(2026, 12, 20),
        status=status,
    )


# 레시피 목록·검색 (REC-04)
class RecipeListTests(APITestCase):
    def setUp(self):
        # 비회원 호출 횟수가 다른 테스트에서 넘어오지 않게 초기화
        cache.clear()

        self.tofu = IngredientGroup.objects.create(group_name="두부", category="두부·콩")
        self.green_onion = IngredientGroup.objects.create(group_name="대파", category="채소·과일")
        self.kimchi = IngredientGroup.objects.create(group_name="김치", category="반찬")

        # 셀 재료가 없는 사용자 레시피 (M = 0)
        self.noodle = create_recipe("user", None, "우리집 국수")

        # M = 3: 두부(두 번 나와도 하나), 대파, 그룹 없는 곤약 / 양념과 물은 빼고 셈
        self.jorim = create_recipe("public", "1", "두부조림")
        add_ingredient(self.jorim, "두부", self.tofu)
        add_ingredient(self.jorim, "연두부", self.tofu)
        add_ingredient(self.jorim, "다진 대파", self.green_onion)
        add_ingredient(self.jorim, "곤약")
        add_ingredient(self.jorim, "간장", is_seasoning=True)
        add_ingredient(self.jorim, "물")

        # M = 2
        self.stew = create_recipe("public", "2", "김치찌개")
        self.stew.dish_type = "국&찌개"
        self.stew.save()
        add_ingredient(self.stew, "김치", self.kimchi)
        add_ingredient(self.stew, "두부", self.tofu)

        # M = 1
        self.rice = create_recipe("public", "3", "파프리카볶음밥")
        add_ingredient(self.rice, "파프리카")

        self.user = User.objects.create_user(
            email="dang@example.com", password="x", nickname="dang"
        )

    def get_list(self, **params):
        return self.client.get(reverse("recipe_list"), params)

    # 응답에서 메뉴명만 순서대로 꺼냄
    def get_names(self, **params):
        names = []
        for row in self.get_list(**params).data["results"]:
            names.append(row["recipe_name"])
        return names

    # 응답에서 메뉴명별 (N, M)을 꺼냄
    def get_counts(self, **params):
        counts = {}
        for row in self.get_list(**params).data["results"]:
            counts[row["recipe_name"]] = (row["owned_cnt"], row["total_cnt"])
        return counts

    # 목록·필터·페이지
    def test_guest_sees_active_recipes_without_owned_counts(self):
        self.rice.is_active = False
        self.rice.save()

        response = self.get_list()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)
        self.assertEqual(
            response.data["results"][1],
            {
                "recipe_id": self.jorim.recipe_id,
                "recipe_name": "두부조림",
                "image_url": None,
                "dish_type": None,
                "source": "public",
                "owned_cnt": None,
                "total_cnt": None,
                "like_cnt": 0,
                "is_liked": False,
            },
        )

    def test_filters_by_dish_type_and_source(self):
        self.assertEqual(self.get_names(dish_type="국&찌개"), ["김치찌개"])
        self.assertEqual(self.get_names(source="user"), ["우리집 국수"])
        self.assertEqual(self.get_names(dish_type="국&찌개", source="user"), [])

    def test_wrong_query_value_is_400(self):
        wrong_params = [
            {"dish_type": "없음"},
            {"source": "x"},
            {"sort": "x"},
            {"q": "가" * 51},
        ]
        for params in wrong_params:
            with self.subTest(params=params):
                response = self.get_list(**params)

                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["error"]["code"], "validation_error")

    def test_pages_have_12_recipes(self):
        # 이미 있는 4건에 9건을 더해 13건
        for number in range(9):
            create_recipe("user", None, f"추가 {number}")

        first = self.get_list().data
        second = self.get_list(page=2).data

        self.assertEqual(len(first["results"]), 12)
        self.assertEqual(first["count"], 13)
        self.assertEqual(first["page"], 1)
        self.assertEqual(first["next"], 2)
        self.assertTrue(first["has_next"])
        self.assertEqual(len(second["results"]), 1)
        self.assertIsNone(second["next"])
        self.assertFalse(second["has_next"])

    def test_missing_page_is_404(self):
        response = self.get_list(page=2)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "not_found")

    # 검색
    def test_search_puts_name_match_before_ingredient_match(self):
        # 먼저 만든 된장국도 재료로만 맞으면 메뉴명에 맞은 두부조림 아래
        Recipe.objects.filter(pk=self.noodle.pk).update(recipe_name="된장국")
        add_ingredient(self.noodle, "두부", self.tofu)

        self.assertEqual(self.get_names(q="두부"), ["두부조림", "된장국", "김치찌개"])

    def test_search_ingredient_needs_same_name(self):
        # "파"는 메뉴명에는 포함으로 찾고, 재료 "다진 대파"에는 걸리지 않음
        self.assertEqual(self.get_names(q="파"), ["파프리카볶음밥"])

    def test_search_finds_group_name(self):
        # 재료명은 "다진 대파"지만 그룹이 대파
        self.assertEqual(self.get_names(q="대파"), ["두부조림"])

    def test_search_finds_similar_name(self):
        self.assertEqual(self.get_names(q="김치찌게"), ["김치찌개"])

    def test_search_needs_every_word(self):
        self.assertEqual(self.get_names(q="김치 두부"), ["김치찌개"])
        self.assertEqual(self.get_names(q="김치 파프리카"), [])

    def test_blank_search_returns_all(self):
        self.assertEqual(self.get_list(q="  ").data["count"], 4)

    # 내 재료 N/M
    def test_member_sees_owned_counts(self):
        other = User.objects.create_user(email="other@example.com", password="x", nickname="other")
        add_stock(self.user, self.tofu)
        # 다 쓴 재료와 다른 사용자의 재료는 세지 않음
        add_stock(self.user, self.green_onion, status="used_up")
        add_stock(other, self.kimchi)
        self.client.force_authenticate(user=self.user)

        self.assertEqual(
            self.get_counts(),
            {
                "우리집 국수": (0, 0),
                "두부조림": (1, 3),
                "김치찌개": (1, 2),
                "파프리카볶음밥": (0, 1),
            },
        )

    def test_owned_ratio_sorts_high_first_and_empty_last(self):
        add_stock(self.user, self.tofu)
        self.client.force_authenticate(user=self.user)

        self.assertEqual(
            self.get_names(sort="owned_ratio"),
            ["김치찌개", "두부조림", "파프리카볶음밥", "우리집 국수"],
        )

    def test_owned_cnt_sorts_more_owned_first(self):
        add_stock(self.user, self.tofu)
        add_stock(self.user, self.green_onion)
        self.client.force_authenticate(user=self.user)

        # 두부조림 2/3, 김치찌개 1/2, 가진 재료가 없으면 부족한 재료가 적은 순
        self.assertEqual(
            self.get_names(sort="owned_cnt"),
            ["두부조림", "김치찌개", "우리집 국수", "파프리카볶음밥"],
        )

    def test_guest_owned_sort_is_default_order(self):
        for sort in ["owned_ratio", "owned_cnt"]:
            with self.subTest(sort=sort):
                self.assertEqual(self.get_names(sort=sort), self.get_names())

    # 좋아요와 즐겨찾기
    def like(self, recipe, method="post"):
        request = getattr(self.client, method)
        return request(reverse("recipe_like", args=[recipe.recipe_id]))

    def test_like_twice_counts_once_and_unlike(self):
        self.client.force_authenticate(user=self.user)

        self.assertEqual(self.like(self.jorim).data, {"is_liked": True, "like_cnt": 1})
        self.assertEqual(self.like(self.jorim).data, {"is_liked": True, "like_cnt": 1})
        self.assertEqual(self.like(self.jorim, "delete").data, {"is_liked": False, "like_cnt": 0})
        self.assertEqual(self.like(self.jorim, "delete").status_code, 200)

    def test_list_shows_likes_with_correct_owned_counts(self):
        other = User.objects.create_user(email="other@example.com", password="x", nickname="other")
        RecipeLike.objects.create(recipe=self.jorim, user=other)
        RecipeLike.objects.create(recipe=self.jorim, user=self.user)
        RecipeLike.objects.create(recipe=self.stew, user=other)
        add_stock(self.user, self.tofu)
        self.client.force_authenticate(user=self.user)

        likes = {}
        for row in self.get_list().data["results"]:
            likes[row["recipe_name"]] = (row["like_cnt"], row["is_liked"])
        self.assertEqual(likes["두부조림"], (2, True))
        self.assertEqual(likes["김치찌개"], (1, False))
        self.assertEqual(likes["우리집 국수"], (0, False))
        self.assertEqual(self.get_counts()["두부조림"], (1, 3))

    def test_favorite_shows_only_my_likes(self):
        other = User.objects.create_user(email="other@example.com", password="x", nickname="other")
        RecipeLike.objects.create(recipe=self.stew, user=other)
        RecipeLike.objects.create(recipe=self.jorim, user=self.user)
        RecipeLike.objects.create(recipe=self.noodle, user=self.user)
        self.client.force_authenticate(user=self.user)

        self.assertEqual(self.get_names(source="favorite"), ["우리집 국수", "두부조림"])
        self.assertEqual(self.get_names(source="favorite", q="두부"), ["두부조림"])

    def test_guest_cannot_like_or_see_favorite(self):
        self.assertEqual(self.like(self.jorim).status_code, 401)
        self.assertEqual(self.get_list(source="favorite").status_code, 401)

    def test_cannot_like_missing_or_private_recipe(self):
        author = User.objects.create_user(
            email="author@example.com", password="x", nickname="author", is_public=False
        )
        Recipe.objects.filter(pk=self.noodle.pk).update(author=author)
        Recipe.objects.filter(pk=self.rice.pk).update(is_active=False)
        self.client.force_authenticate(user=self.user)

        self.assertEqual(self.like(self.noodle).status_code, 403)
        self.assertEqual(self.like(self.rice).status_code, 404)
        self.assertFalse(RecipeLike.objects.exists())

    # 호출 제한
    def test_guest_is_limited_to_60_per_minute(self):
        for _ in range(60):
            self.assertEqual(self.get_list().status_code, 200)

        # 헤더로 다른 IP인 척해도 막힘
        response = self.client.get(reverse("recipe_list"), HTTP_X_FORWARDED_FOR="9.9.9.9")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["error"]["code"], "too_many_requests")

        # 회원은 제한하지 않음
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.get_list().status_code, 200)


# 레시피 상세 (REC-03)
class RecipeDetailTests(APITestCase):
    def setUp(self):
        # 비회원 호출 횟수가 다른 테스트에서 넘어오지 않게 초기화
        cache.clear()

        self.tofu = IngredientGroup.objects.create(group_name="두부", category="두부·콩")
        self.green_onion = IngredientGroup.objects.create(group_name="대파", category="채소·과일")

        # M = 3: 두부, 대파, 그룹 없는 곤약 / 양념과 물은 빼고 셈
        self.jorim = create_recipe("public", "1", "두부조림")
        self.jorim.steps = [
            {
                "order": 1,
                "text": "두부를 썬다.",
                "image_url": None,
            }
        ]
        self.jorim.tip = "약한 불에서 조려요."
        self.jorim.save()
        add_ingredient(self.jorim, "두부", self.tofu)
        add_ingredient(self.jorim, "다진 대파", self.green_onion)
        add_ingredient(self.jorim, "곤약")
        add_ingredient(self.jorim, "간장", is_seasoning=True)
        add_ingredient(self.jorim, "물")

        self.user = User.objects.create_user(
            email="dang@example.com", password="x", nickname="dang"
        )

    def get_detail(self, recipe_id):
        return self.client.get(reverse("recipe_detail", args=[recipe_id]))

    # 응답에서 재료명별 보유 여부를 꺼냄
    def get_statuses(self, response):
        statuses = {}
        for row in response.data["ingredients"]:
            statuses[row["ingredient_name"]] = row["owned_status"]
        return statuses

    # 기본 정보·비회원
    def test_guest_sees_recipe_without_owned_values(self):
        response = self.get_detail(self.jorim.recipe_id)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["recipe_name"], "두부조림")
        self.assertEqual(response.data["tip"], "약한 불에서 조려요.")
        self.assertEqual(response.data["steps"], self.jorim.steps)
        self.assertEqual(len(response.data["ingredients"]), 5)

        # 아직 연결 전인 값과 회원에게만 주는 값
        self.assertIsNone(response.data["author"])
        self.assertIsNone(response.data["feed_post_id"])
        self.assertIsNone(response.data["recommendation"])
        self.assertIsNone(response.data["owned_cnt"])
        self.assertIsNone(response.data["total_cnt"])
        self.assertFalse(response.data["can_complete"])
        self.assertIsNone(response.data["ingredients"][0]["owned_status"])

    def test_missing_recipe_is_404(self):
        response = self.get_detail(self.jorim.recipe_id + 1)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "not_found")

    # 보유 표시와 내 재료 N/M
    def test_member_sees_owned_status_and_counts(self):
        add_stock(self.user, self.tofu)
        # 다 쓴 재료는 보유가 아님
        add_stock(self.user, self.green_onion, status="used_up")
        self.client.force_authenticate(user=self.user)

        response = self.get_detail(self.jorim.recipe_id)

        self.assertEqual(response.data["owned_cnt"], 1)
        self.assertEqual(response.data["total_cnt"], 3)
        self.assertTrue(response.data["can_complete"])
        self.assertEqual(
            self.get_statuses(response),
            {
                "두부": "owned",
                "다진 대파": "missing",
                "곤약": "missing",
                "간장": "missing",
                "물": "unknown",
            },
        )

    def test_counts_are_same_as_list(self):
        add_stock(self.user, self.tofu)
        self.client.force_authenticate(user=self.user)

        detail = self.get_detail(self.jorim.recipe_id).data
        card = self.client.get(reverse("recipe_list")).data["results"][0]

        self.assertEqual(detail["owned_cnt"], card["owned_cnt"])
        self.assertEqual(detail["total_cnt"], card["total_cnt"])

    # 비활성 레시피
    def test_inactive_recipe_is_shown_but_cannot_complete(self):
        self.jorim.is_active = False
        self.jorim.save()
        self.client.force_authenticate(user=self.user)

        response = self.get_detail(self.jorim.recipe_id)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["is_active"])
        self.assertEqual(response.data["recipe_name"], "두부조림")
        self.assertFalse(response.data["can_complete"])

    # 호출 제한
    def test_guest_limit_is_shared_with_list(self):
        for _ in range(60):
            self.assertEqual(self.get_detail(self.jorim.recipe_id).status_code, 200)

        # 상세에서 다 쓰면 목록도 막힘
        response = self.client.get(reverse("recipe_list"))
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.data["error"]["code"], "too_many_requests")

        # 회원은 제한하지 않음
        self.client.force_authenticate(user=self.user)
        self.assertEqual(self.get_detail(self.jorim.recipe_id).status_code, 200)

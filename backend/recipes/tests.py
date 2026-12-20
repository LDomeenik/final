import json
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from ingredients.models import IngredientGroup

from .models import EMBEDDING_DIMENSIONS, Recipe, RecipeIngredient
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

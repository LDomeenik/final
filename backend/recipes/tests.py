from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from .models import Recipe
from .services import (
    RecipeApiCodeError,
    RecipeApiError,
    build_steps,
    clean_step_text,
    fetch_recipe_page,
    read_page,
    to_https,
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

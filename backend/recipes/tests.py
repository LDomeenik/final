from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Recipe
from .services import build_steps, clean_step_text, to_https


# 테스트용 레시피 생성
def create_recipe(source, source_recipe_id, name="두부조림"):
    return Recipe.objects.create(
        source=source,
        source_recipe_id=source_recipe_id,
        recipe_name=name,
        is_recommendable=False,
    )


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

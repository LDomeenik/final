from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Recipe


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

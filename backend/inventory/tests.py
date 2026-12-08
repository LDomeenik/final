"""
재고 기능 테스트입니다.
"""

from datetime import date

from django.test import TestCase

from ingredients.models import Ingredient, IngredientGroup

from .services import calculate_expiry_date


# 예상 소비기한 계산
class CalculateExpiryDateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # 테스트용 데이터: 계란 (냉장 21일, 냉동·실온 불가)
        group = IngredientGroup.objects.create(group_name="계란", category="유제품·계란")
        cls.egg = Ingredient.objects.create(
            group=group,
            ingredient_name="계란",
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=21,
            freezer_days=None,
            room_days=None,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=Ingredient.QuantityMode.COUNT,
            default_unit="개",
        )

    def test_구매일에_보관_위치별_일수를_더함(self):
        result = calculate_expiry_date(self.egg, Ingredient.Storage.FRIDGE, date(2026, 12, 8))

        self.assertEqual(result, date(2026, 12, 29))

    def test_달과_해가_넘어가도_계산됨(self):
        result = calculate_expiry_date(self.egg, Ingredient.Storage.FRIDGE, date(2026, 12, 25))

        self.assertEqual(result, date(2027, 1, 15))

    def test_보관할_수_없는_위치면_ValueError(self):
        with self.assertRaises(ValueError):
            calculate_expiry_date(self.egg, Ingredient.Storage.FREEZER, date(2026, 12, 8))

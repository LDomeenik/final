"""
재고 기능 테스트입니다.
"""

from datetime import date
from decimal import Decimal

import time_machine
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from ingredients.models import Ingredient, IngredientGroup

from .models import InventoryEvent, InventoryItem
from .services import (
    calculate_days_left,
    calculate_expiry_date,
    create_inventory_items,
    get_available_storages,
)
from .units import convert_to_default_unit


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

    def test_일수가_있는_위치만_보관_가능(self):
        self.assertEqual(get_available_storages(self.egg), ["fridge"])


# 기본 단위로 변환
class ConvertToDefaultUnitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # 테스트용 재료: 대파(g), 우유(ml), 계란(개)
        cls.green_onion = cls.make_ingredient("대파", Ingredient.QuantityMode.AMOUNT, "g")
        cls.milk = cls.make_ingredient("우유", Ingredient.QuantityMode.AMOUNT, "ml")
        cls.egg = cls.make_ingredient("계란", Ingredient.QuantityMode.COUNT, "개")

    @staticmethod
    def make_ingredient(name, quantity_mode, default_unit):
        # 단위 테스트에 필요 없는 값은 고정 값으로 채움
        group = IngredientGroup.objects.create(group_name=name, category="테스트")
        return Ingredient.objects.create(
            group=group,
            ingredient_name=name,
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=7,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=quantity_mode,
            default_unit=default_unit,
        )

    def test_kg을_g으로_바꿈(self):
        result = convert_to_default_unit(self.green_onion, Decimal("1.5"), "KG")

        self.assertEqual(result, Decimal("1500"))

    def test_특수기호_리터를_ml로_바꿈(self):
        result = convert_to_default_unit(self.milk, 1, "ℓ")

        self.assertEqual(result, 1000)

    def test_구는_개와_같음(self):
        result = convert_to_default_unit(self.egg, 15, "구")

        self.assertEqual(result, 15)

    def test_개입은_개와_같음(self):
        result = convert_to_default_unit(self.egg, 8, "개입")

        self.assertEqual(result, 8)

    def test_단위가_없으면_그대로(self):
        result = convert_to_default_unit(self.egg, 5, None)

        self.assertEqual(result, 5)

    def test_공백만_있으면_그대로(self):
        result = convert_to_default_unit(self.egg, 5, "  ")

        self.assertEqual(result, 5)

    def test_종류가_다르면_ValueError(self):
        with self.assertRaises(ValueError):
            convert_to_default_unit(self.milk, 200, "g")

    def test_모르는_단위면_ValueError(self):
        with self.assertRaises(ValueError):
            convert_to_default_unit(self.green_onion, 1, "단")

    def test_기본_단위가_없는_재료면_ValueError(self):
        salt = self.make_ingredient("소금", Ingredient.QuantityMode.PRESENCE, None)

        with self.assertRaises(ValueError):
            convert_to_default_unit(salt, 1, "g")


# 남은 일수 계산
class CalculateDaysLeftTests(SimpleTestCase):
    def test_기한_전이면_양수(self):
        self.assertEqual(calculate_days_left(date(2026, 12, 13), today=date(2026, 12, 10)), 3)

    def test_기한_당일이면_0(self):
        self.assertEqual(calculate_days_left(date(2026, 12, 10), today=date(2026, 12, 10)), 0)

    def test_기한이_지나면_음수(self):
        self.assertEqual(calculate_days_left(date(2026, 12, 9), today=date(2026, 12, 10)), -1)


# 재고 등록 서비스
class CreateInventoryItemsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # 테스트용 데이터: 사용자 1명, 계란 (냉장 21일, 냉동·실온 불가)
        cls.user = get_user_model().objects.create_user(
            email="tester@example.com",
            password="pass1234!",
            nickname="테스터",
        )
        group = IngredientGroup.objects.create(group_name="계란", category="유제품·계란")
        cls.egg = Ingredient.objects.create(
            group=group,
            ingredient_name="계란",
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=21,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=Ingredient.QuantityMode.COUNT,
            default_unit="개",
        )

    def make_data(self, storage, purchase_date=date(2026, 12, 10)):
        # serializer가 정리한 뒤의 모양 (계란 10개, 5,000원)
        return {
            "ingredient": self.egg,
            "quantity": Decimal("10"),
            "unit": "개",
            "purchase_date": purchase_date,
            "storage": storage,
            "price": 5000,
        }

    # 오늘을 12/10(한국 시간)로 고정
    @time_machine.travel("2026-12-10 12:00 +0900")
    def test_재고와_created_이벤트를_함께_만듦(self):
        # 구매일 12/5 (등록일 12/10과 다르게 해서 days_left가 오늘 기준인지 확인)
        created = create_inventory_items(self.user, [self.make_data("fridge", date(2026, 12, 5))])

        # 재고: 최초 수량 = 남은 수량, 소비기한 = 12/5 + 21일
        self.assertEqual(len(created), 1)
        item = created[0]
        self.assertEqual(item.user, self.user)
        self.assertEqual(item.initial_quantity, Decimal("10"))
        self.assertEqual(item.remaining_quantity, Decimal("10"))
        self.assertEqual(item.purchase_price, 5000)
        self.assertEqual(item.expected_expiry_date, date(2026, 12, 26))
        self.assertEqual(item.status, InventoryItem.Status.ACTIVE)

        # 이벤트: 정확히 1건 (아니면 get()에서 오류)
        event = item.events.get()
        self.assertEqual(event.event_type, InventoryEvent.EventType.CREATED)
        self.assertEqual(event.quantity_delta, Decimal("10"))
        self.assertEqual(event.storage_after, Ingredient.Storage.FRIDGE)
        self.assertEqual(event.expiry_after, date(2026, 12, 26))
        self.assertEqual(event.days_left, 16)  # 12/26 - 12/10
        self.assertEqual(event.effective_date, date(2026, 12, 10))

    def test_한_건이라도_실패하면_전부_저장하지_않음(self):
        # 두 번째 건은 계란 냉동 (serializer를 거치지 않고 직접 넣어 서비스의 안전장치를 확인)
        items = [self.make_data("fridge"), self.make_data("freezer")]

        with self.assertRaises(ValueError):
            create_inventory_items(self.user, items)

        self.assertEqual(InventoryItem.objects.count(), 0)
        self.assertEqual(InventoryEvent.objects.count(), 0)

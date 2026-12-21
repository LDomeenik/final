"""
재고 기능 테스트입니다.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import time_machine
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.test import APIClient

from common.exceptions import ConflictError
from ingredients.models import Ingredient, IngredientGroup
from scores.models import ScoreRule

from .models import InventoryEvent, InventoryItem
from .services import (
    SEASONING_CATEGORY,
    calculate_days_left,
    calculate_expiry_date,
    calculate_remaining_value,
    calculate_revertible_until,
    calculate_usage_quantity,
    calculate_value_delta,
    consume_inventory_items,
    create_inventory_items,
    get_available_storages,
    get_use_first_group_ids,
    select_use_first,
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


# 재료 직접 추가 API (POST /api/v1/inventory-items/)
class InventoryItemCreateAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # 테스트용 데이터: 사용자, 계란(개수·냉장만), 대파(g·채소)
        cls.user = get_user_model().objects.create_user(
            email="api@example.com",
            password="pass1234!",
            nickname="API테스터",
        )
        egg_group = IngredientGroup.objects.create(group_name="계란", category="유제품·계란")
        cls.egg = Ingredient.objects.create(
            group=egg_group,
            ingredient_name="계란",
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=21,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=Ingredient.QuantityMode.COUNT,
            default_unit="개",
        )
        onion_group = IngredientGroup.objects.create(group_name="대파", category="채소·과일")
        cls.green_onion = Ingredient.objects.create(
            group=onion_group,
            ingredient_name="대파",
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=7,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=Ingredient.QuantityMode.AMOUNT,
            default_unit="g",
        )
        cls.url = reverse("inventory_item_list")

    def setUp(self):
        # 로그인한 상태로 요청 (인증 방식이 JWT로 바뀌어도 이 테스트는 그대로)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @time_machine.travel("2026-12-10 12:00 +0900")
    def test_정상이면_201과_냉장고_형식으로_응답(self):
        body = {"items": [{"ingredient_id": self.green_onion.pk, "quantity": "0.5", "unit": "kg"}]}

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 201)
        item = response.json()["created_items"][0]
        self.assertEqual(item["zone"], "vegetable")
        self.assertEqual(item["quantity"]["remaining"], 500)
        self.assertEqual(item["quantity"]["text"], "많음")
        self.assertEqual(
            item["expiry"],
            {
                "expected_date": "2026-12-17",
                "days_left": 7,
                "status": "ok",
                "source": "auto",
            },
        )
        self.assertEqual(InventoryItem.objects.filter(user=self.user).count(), 1)

    def test_검증_오류면_400과_항목_위치로_응답하고_아무것도_저장하지_않음(self):
        body = {
            "items": [
                {"ingredient_id": self.green_onion.pk, "quantity": 100},
                {
                    "ingredient_id": self.egg.pk,
                    "quantity": 10,
                    "purchase_date": "2099-01-01",
                    "storage": "freezer",
                },
            ]
        }

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 400)
        error = response.json()["error"]
        self.assertEqual(error["code"], "validation_error")
        self.assertEqual(set(error["fields"]), {"items.1.purchase_date", "items.1.storage"})
        self.assertEqual(InventoryItem.objects.count(), 0)  # 0번 항목도 저장되지 않음

    def test_빈_목록이면_400(self):
        response = self.client.post(self.url, {"items": []}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.json()["error"]["fields"])

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)
        body = {"items": [{"ingredient_id": self.egg.pk, "quantity": 10}]}

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")


# 냉장고 조회 API (GET /api/v1/inventory-items/)
@time_machine.travel(date(2026, 12, 11), tick=False)
class InventoryItemListAPITests(TestCase):
    """
    오늘을 2026-12-11로 고정하고 냉장고 목록·요약을 확인합니다.

    - A 냉장 12/13 (D-2, expiring) / B 냉장 12/25 (ok) / C 냉동 12/31 (ok)
    - D 냉장 12/05 (기한 지남 + 확인 요청에 응답 없음, check_needed)
    - E 등록 취소 / F 다른 사용자 재고 → 목록·요약에 나오면 안 됨
    """

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="fridge@example.com", password="pass1234!", nickname="냉장고주인"
        )
        cls.other = User.objects.create_user(
            email="other@example.com", password="pass1234!", nickname="다른사람"
        )

        group = IngredientGroup.objects.create(group_name="계란", category="유제품·계란")
        cls.egg = Ingredient.objects.create(
            group=group,
            ingredient_name="계란",
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=21,
            freezer_days=30,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=Ingredient.QuantityMode.COUNT,
            default_unit="개",
        )

        # 소비기한을 직접 넣어서 남은 일수가 바로 보이게 함
        cls.a = cls.make_item(cls.user, date(2026, 12, 13))
        cls.b = cls.make_item(cls.user, date(2026, 12, 25))
        cls.c = cls.make_item(cls.user, date(2026, 12, 31), storage=Ingredient.Storage.FREEZER)
        cls.d = cls.make_item(
            cls.user,
            date(2026, 12, 5),
            check_requested_at=timezone.make_aware(datetime(2026, 12, 6, 9, 0)),
        )
        cls.e = cls.make_item(cls.user, date(2026, 12, 20), status=InventoryItem.Status.CANCELLED)
        cls.f = cls.make_item(cls.other, date(2026, 12, 12))

        cls.url = reverse("inventory_item_list")

    @classmethod
    def make_item(cls, user, expiry_date, storage=Ingredient.Storage.FRIDGE, **extra):
        # 테스트용 재고 1건 (계란 1개)
        return InventoryItem.objects.create(
            user=user,
            ingredient=cls.egg,
            purchase_date=date(2026, 12, 1),
            initial_quantity=1,
            remaining_quantity=1,
            unit="개",
            storage=storage,
            expected_expiry_date=expiry_date,
            **extra,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_내_active_재고만_소비기한_순으로_응답(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        ids = [row["item_id"] for row in response.json()["results"]]
        # D(12/05) → A(12/13) → B(12/25) → C(12/31), E·F는 없음
        self.assertEqual(ids, [self.d.pk, self.a.pk, self.b.pk, self.c.pk])

    def test_남은_일수와_상태를_오늘_기준으로_계산(self):
        response = self.client.get(self.url)

        expiry = {row["item_id"]: row["expiry"] for row in response.json()["results"]}
        self.assertEqual(expiry[self.a.pk]["days_left"], 2)
        self.assertEqual(expiry[self.a.pk]["status"], "expiring")
        self.assertEqual(expiry[self.b.pk]["status"], "ok")
        self.assertEqual(expiry[self.d.pk]["days_left"], -6)
        self.assertEqual(expiry[self.d.pk]["status"], "check_needed")

    def test_요약_숫자(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.json()["summary"],
            {"total_count": 4, "expiring_count": 1, "check_needed_count": 1},
        )

    def test_요약과_목록의_status_개수가_같음(self):
        # 요약(DB 집계)과 목록(파이썬 계산)이 같은 기준인지 확인
        body = self.client.get(self.url).json()
        statuses = [row["expiry"]["status"] for row in body["results"]]

        self.assertEqual(body["summary"]["total_count"], len(statuses))
        self.assertEqual(body["summary"]["expiring_count"], statuses.count("expiring"))
        self.assertEqual(body["summary"]["check_needed_count"], statuses.count("check_needed"))

    def test_storage_필터는_목록에만_적용(self):
        response = self.client.get(self.url, {"storage": "fridge"})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            [row["item_id"] for row in body["results"]], [self.d.pk, self.a.pk, self.b.pk]
        )
        self.assertEqual(body["summary"]["total_count"], 4)  # 요약은 전체 기준 그대로

    def test_잘못된_storage면_400(self):
        response = self.client.get(self.url, {"storage": "abc"})

        self.assertEqual(response.status_code, 400)
        error = response.json()["error"]
        self.assertEqual(error["code"], "validation_error")
        self.assertIn("storage", error["fields"])

    def test_재고가_없으면_빈_목록과_0(self):
        empty_user = get_user_model().objects.create_user(
            email="empty@example.com", password="pass1234!", nickname="빈냉장고"
        )
        self.client.force_authenticate(user=empty_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "summary": {"total_count": 0, "expiring_count": 0, "check_needed_count": 0},
                "results": [],
            },
        )

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")

    def test_재고_수와_상관없이_쿼리_수가_같음(self):
        # 요약 1번 + 목록 1번 (재료·그룹은 JOIN으로 함께 조회, N+1 방지)
        with self.assertNumQueries(2):
            self.client.get(self.url)

        for day in range(14, 19):
            self.make_item(self.user, date(2026, 12, day))

        with self.assertNumQueries(2):
            self.client.get(self.url)


# 남은 가치 계산 (DB 없이 재고 객체만 만들어 확인)
class CalculateRemainingValueTests(SimpleTestCase):
    def make_item(self, price, initial, remaining):
        return InventoryItem(
            purchase_price=price,
            initial_quantity=None if initial is None else Decimal(initial),
            remaining_quantity=None if remaining is None else Decimal(remaining),
        )

    def test_다_남아_있으면_구매_가격_그대로(self):
        self.assertEqual(calculate_remaining_value(self.make_item(1800, 1, 1)), 1800)

    def test_남은_비율만큼(self):
        self.assertEqual(calculate_remaining_value(self.make_item(5000, 300, 150)), 2500)

    def test_나누어_떨어지지_않으면_원_단위_반올림(self):
        self.assertEqual(calculate_remaining_value(self.make_item(1000, 3, 1)), 333)

    def test_0_5는_올림(self):
        # 파이썬 round()였다면 2 (짝수 쪽으로 보냄)
        self.assertEqual(calculate_remaining_value(self.make_item(5, 2, 1)), 3)

    def test_가격이_없으면_None(self):
        self.assertIsNone(calculate_remaining_value(self.make_item(None, 1, 1)))

    def test_presence_재료는_구매_가격_전액(self):
        self.assertEqual(calculate_remaining_value(self.make_item(3000, None, None)), 3000)


# 재고 상세 API (GET /api/v1/inventory-items/{item_id}/)
@time_machine.travel(date(2026, 12, 11), tick=False)
class InventoryItemDetailAPITests(TestCase):
    """
    오늘을 2026-12-11로 고정하고 재고 상세를 확인합니다.

    - 두부: 개수 재료, 냉장만 가능, 개봉 후 2일
    - 간장: presence 재료, 냉장·실온 가능
    - 계란: 개봉 개념 없음 (opened_days = None)
    """

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="detail@example.com", password="pass1234!", nickname="상세주인"
        )
        cls.other = User.objects.create_user(
            email="other2@example.com", password="pass1234!", nickname="다른사람2"
        )

        cls.tofu = cls.make_ingredient(
            "두부", "가공식품", fridge_days=7, opened_days=2, mode="count", unit="개"
        )
        cls.soy = cls.make_ingredient(
            "간장",
            "음료·소스·양념",
            default_storage=Ingredient.Storage.ROOM,
            fridge_days=365,
            room_days=365,
            opened_days=180,
            mode="presence",
            unit=None,
        )
        cls.egg = cls.make_ingredient(
            "계란", "유제품·계란", fridge_days=21, mode="count", unit="개"
        )

        # 실제 등록 흐름(created 이벤트 포함)으로 재고를 만듦
        tofu_item, soy_item, egg_item = create_inventory_items(
            cls.user,
            [
                cls.item_data(cls.tofu, 1, "개", Ingredient.Storage.FRIDGE, 1800),
                cls.item_data(cls.soy, None, None, Ingredient.Storage.ROOM, 3000),
                cls.item_data(cls.egg, 10, "개", Ingredient.Storage.FRIDGE, None),
            ],
        )
        cls.tofu_item, cls.soy_item, cls.egg_item = tofu_item, soy_item, egg_item
        [cls.other_item] = create_inventory_items(
            cls.other, [cls.item_data(cls.tofu, 1, "개", Ingredient.Storage.FRIDGE, 1800)]
        )

    @classmethod
    def make_ingredient(cls, name, category, mode, unit, default_storage="fridge", **days):
        # 테스트용 표준 재료 (그룹도 같이 만듦)
        group = IngredientGroup.objects.create(group_name=name, category=category)
        return Ingredient.objects.create(
            group=group,
            ingredient_name=name,
            default_storage=default_storage,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=mode,
            default_unit=unit,
            **days,
        )

    @staticmethod
    def item_data(ingredient, quantity, unit, storage, price):
        # create_inventory_items()가 받는 모양 (serializer가 정리한 뒤의 값)
        return {
            "ingredient": ingredient,
            "quantity": quantity,
            "unit": unit,
            "purchase_date": date(2026, 12, 11),
            "storage": storage,
            "price": price,
        }

    def url(self, item_id):
        return reverse("inventory_item_detail", args=[item_id])

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_내_재고면_200과_상세_필드(self):
        response = self.client.get(self.url(self.tofu_item.pk))

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["item_id"], self.tofu_item.pk)
        self.assertEqual(body["expiry"]["days_left"], 7)  # 목록 형식 필드도 함께
        self.assertEqual(body["status"], "active")
        self.assertEqual(body["remaining_value"], 1800)
        self.assertEqual(body["available_storages"], ["fridge"])
        self.assertTrue(body["has_opened_days"])
        self.assertIsNone(body["share_post_id"])
        self.assertTrue(body["cancelable"])
        self.assertEqual(len(body["events"]), 1)
        self.assertEqual(body["events"][0]["event_type"], "created")
        self.assertEqual(body["events"][0]["quantity_delta"], 1)  # 문자열이 아니라 숫자
        self.assertFalse(body["events"][0]["revertible"])

    def test_presence_재료(self):
        body = self.client.get(self.url(self.soy_item.pk)).json()

        self.assertEqual(body["remaining_value"], 3000)  # 수량이 없으므로 구매 가격 전액
        self.assertEqual(body["quantity"]["text"], "있음")
        self.assertEqual(body["available_storages"], ["fridge", "room"])
        self.assertIsNone(body["events"][0]["quantity_delta"])

    def test_개봉_개념이_없고_가격이_없는_재료(self):
        body = self.client.get(self.url(self.egg_item.pk)).json()

        self.assertFalse(body["has_opened_days"])
        self.assertIsNone(body["remaining_value"])

    def test_다른_처리가_있으면_등록_취소_불가이고_이력은_최신순(self):
        opened = InventoryEvent.objects.create(
            item=self.tofu_item,
            event_type=InventoryEvent.EventType.OPENED,
            effective_date=date(2026, 12, 11),
        )

        body = self.client.get(self.url(self.tofu_item.pk)).json()

        self.assertFalse(body["cancelable"])
        self.assertEqual(
            [event["event_id"] for event in body["events"]],
            [opened.pk, self.tofu_item.events.get(event_type="created").pk],
        )

    def test_보관_중이_아닌_재고도_조회되고_등록_취소_불가(self):
        self.egg_item.status = InventoryItem.Status.USED_UP
        self.egg_item.save(update_fields=["status"])

        response = self.client.get(self.url(self.egg_item.pk))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "used_up")
        self.assertFalse(response.json()["cancelable"])

    def test_다른_사용자의_재고면_404(self):
        response = self.client.get(self.url(self.other_item.pk))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "not_found")

    def test_없는_재고면_404(self):
        response = self.client.get(self.url(999999))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "not_found")

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url(self.tofu_item.pk))

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")

    def test_이벤트_수와_상관없이_쿼리_수가_같음(self):
        # 재고(재료·그룹 JOIN) 1번 + 이벤트 1번 (cancelable도 미리 불러온 이벤트를 씀)
        with self.assertNumQueries(2):
            self.client.get(self.url(self.tofu_item.pk))

        for _ in range(3):
            InventoryEvent.objects.create(
                item=self.tofu_item,
                event_type=InventoryEvent.EventType.ADJUSTED,
                effective_date=date(2026, 12, 11),
            )

        with self.assertNumQueries(2):
            self.client.get(self.url(self.tofu_item.pk))


# 남은 양 변화 금액 (DB 없이 재고 객체만 만들어 확인)
class CalculateValueDeltaTests(SimpleTestCase):
    def make_item(self, price, initial):
        return InventoryItem(purchase_price=price, initial_quantity=Decimal(initial))

    def test_줄어들면_소진_금액(self):
        item = self.make_item(5000, 10)
        self.assertEqual(calculate_value_delta(item, Decimal(10), Decimal(7)), 1500)

    def test_늘어나면_음수로_바로잡음(self):
        item = self.make_item(5000, 10)
        self.assertEqual(calculate_value_delta(item, Decimal(7), Decimal(9)), -1000)

    def test_가격이_없으면_None(self):
        item = self.make_item(None, 10)
        self.assertIsNone(calculate_value_delta(item, Decimal(10), Decimal(5)))


# 처리 취소 가능 시각
class CalculateRevertibleUntilTests(SimpleTestCase):
    KST = ZoneInfo("Asia/Seoul")

    def test_평일이면_24시간_뒤(self):
        processed = datetime(2026, 12, 10, 10, 30, 15, 123456, tzinfo=self.KST)  # 목

        result = calculate_revertible_until(processed)

        self.assertEqual(result, datetime(2026, 12, 11, 10, 30, 15, tzinfo=self.KST))

    def test_일요일이면_다음_월요일_00시_30분까지(self):
        processed = datetime(2026, 12, 13, 20, 0, tzinfo=self.KST)  # 일

        result = calculate_revertible_until(processed)

        self.assertEqual(result, datetime(2026, 12, 14, 0, 30, tzinfo=self.KST))

    def test_UTC로_들어와도_한국_시간으로_계산(self):
        processed = datetime(2026, 12, 13, 11, 0, tzinfo=ZoneInfo("UTC"))  # 한국 일 20:00

        result = calculate_revertible_until(processed)

        self.assertEqual(result.isoformat(), "2026-12-14T00:30:00+09:00")


# 사용량 → 차감 수량 계산 (DB 없음)
class CalculateUsageQuantityTests(SimpleTestCase):
    """amount 비율·반올림·최소량, count 범위, presence·방식 불일치를 확인합니다."""

    def make_item(self, mode, remaining):
        return SimpleNamespace(
            ingredient=SimpleNamespace(quantity_mode=mode),
            remaining_quantity=None if remaining is None else Decimal(remaining),
        )

    def test_amount_levels_are_ratio_of_remaining(self):
        pork = self.make_item("amount", "500")
        self.assertEqual(calculate_usage_quantity(pork, "all"), Decimal("500"))
        self.assertEqual(calculate_usage_quantity(pork, "half"), Decimal("250"))
        self.assertEqual(calculate_usage_quantity(pork, "little"), Decimal("125"))

    def test_amount_rounds_to_two_decimals(self):
        pork = self.make_item("amount", "333")
        self.assertEqual(calculate_usage_quantity(pork, "little"), Decimal("83.25"))

    def test_amount_never_rounds_to_zero(self):
        scallion = self.make_item("amount", "0.01")
        self.assertEqual(calculate_usage_quantity(scallion, "little"), Decimal("0.01"))

    def test_count_returns_count(self):
        tofu = self.make_item("count", "3")
        self.assertEqual(calculate_usage_quantity(tofu, "count", 2), Decimal("2"))
        self.assertEqual(calculate_usage_quantity(tofu, "count", 3), Decimal("3"))

    def test_count_out_of_range(self):
        tofu = self.make_item("count", "3")
        for count in (None, 0, 4):
            with self.subTest(count=count), self.assertRaises(ValidationError):
                calculate_usage_quantity(tofu, "count", count)

    def test_level_must_match_mode(self):
        with self.assertRaises(ValidationError):
            calculate_usage_quantity(self.make_item("count", "3"), "half")
        with self.assertRaises(ValidationError):
            calculate_usage_quantity(self.make_item("amount", "500"), "count", 1)

    def test_presence_is_rejected(self):
        with self.assertRaises(ValidationError):
            calculate_usage_quantity(self.make_item("presence", None), "all")


# 레시피 차감 공통 함수
class ConsumeInventoryItemsTests(TestCase):
    """
    기준 날짜 2026-12-11로 차감·used_up·이벤트, 404·409·400, 실패 시 전체 롤백을 확인합니다.

    - 두부: count 3개, 냉장 7일, 1,800원
    - 돼지고기: amount 500g, 냉장 3일, 9,000원
    - 간장: presence
    """

    TODAY = date(2026, 12, 11)

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="cook@example.com", password="pass1234!", nickname="요리하는사람"
        )
        cls.other = User.objects.create_user(
            email="other-cook@example.com", password="pass1234!", nickname="다른사람"
        )
        cls.tofu = cls.make_ingredient("두부", "count", "개", fridge_days=7)
        cls.pork = cls.make_ingredient("돼지고기", "amount", "g", fridge_days=3)
        cls.soy = cls.make_ingredient("간장", "presence", None, fridge_days=365)

    @classmethod
    def make_ingredient(cls, name, mode, unit, **days):
        # 테스트용 표준 재료 (그룹도 같이 만듦)
        group = IngredientGroup.objects.create(group_name=name, category="기타")
        return Ingredient.objects.create(
            group=group,
            ingredient_name=name,
            default_storage=Ingredient.Storage.FRIDGE,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=mode,
            default_unit=unit,
            **days,
        )

    def make_item(self, ingredient, quantity, price, user=None):
        # 실제 등록 흐름(created 이벤트 포함)으로 재고 1건
        [item] = create_inventory_items(
            user or self.user,
            [
                {
                    "ingredient": ingredient,
                    "quantity": quantity,
                    "unit": ingredient.default_unit,
                    "purchase_date": self.TODAY,
                    "storage": Ingredient.Storage.FRIDGE,
                    "price": price,
                }
            ],
        )
        return item

    def consume(self, usages, user=None):
        return consume_inventory_items(user or self.user, usages, today=self.TODAY)

    def test_consume_count_and_amount(self):
        tofu = self.make_item(self.tofu, 3, 1800)
        pork = self.make_item(self.pork, 500, 9000)

        results = self.consume(
            [
                {"item_id": pork.pk, "usage_level": "half"},
                {"item_id": tofu.pk, "usage_level": "count", "count": 1},
            ]
        )

        # item_id 순으로 반환
        self.assertEqual([item.pk for item, _ in results], sorted([tofu.pk, pork.pk]))

        tofu.refresh_from_db()
        pork.refresh_from_db()
        self.assertEqual(tofu.remaining_quantity, Decimal("2"))
        self.assertEqual(pork.remaining_quantity, Decimal("250"))
        self.assertEqual(tofu.status, InventoryItem.Status.ACTIVE)

        event = pork.events.get(event_type=InventoryEvent.EventType.CONSUMED)
        self.assertEqual(event.usage_level, "half")
        self.assertEqual(event.quantity_delta, Decimal("-250"))
        self.assertEqual(event.value_delta, 4500)
        self.assertEqual(event.days_left, 3)
        self.assertEqual(event.effective_date, self.TODAY)

    def test_events_sum_to_remaining(self):
        pork = self.make_item(self.pork, 333, 9000)
        self.consume([{"item_id": pork.pk, "usage_level": "little"}])

        pork.refresh_from_db()
        total = sum(pork.events.values_list("quantity_delta", flat=True))
        self.assertEqual(total, pork.remaining_quantity)

    def test_using_all_marks_used_up(self):
        tofu = self.make_item(self.tofu, 2, 1800)
        pork = self.make_item(self.pork, 500, 9000)

        self.consume(
            [
                {"item_id": tofu.pk, "usage_level": "count", "count": 2},
                {"item_id": pork.pk, "usage_level": "all"},
            ]
        )

        for item in (tofu, pork):
            item.refresh_from_db()
            self.assertEqual(item.remaining_quantity, Decimal("0"))
            self.assertEqual(item.status, InventoryItem.Status.USED_UP)

    def test_price_missing_gives_null_value(self):
        tofu = self.make_item(self.tofu, 3, None)
        [(_, event)] = self.consume([{"item_id": tofu.pk, "usage_level": "count", "count": 1}])
        self.assertIsNone(event.value_delta)

    def test_empty_usages(self):
        self.assertEqual(self.consume([]), [])

    def test_duplicate_item_is_400(self):
        tofu = self.make_item(self.tofu, 3, 1800)
        usage = {"item_id": tofu.pk, "usage_level": "count", "count": 1}
        with self.assertRaises(ValidationError):
            self.consume([usage, usage])

    def test_other_users_item_is_404(self):
        others = self.make_item(self.tofu, 3, 1800, user=self.other)
        with self.assertRaises(NotFound):
            self.consume([{"item_id": others.pk, "usage_level": "count", "count": 1}])

    def test_finished_item_is_409(self):
        tofu = self.make_item(self.tofu, 3, 1800)
        tofu.status = InventoryItem.Status.USED_UP
        tofu.save(update_fields=["status"])
        with self.assertRaises(ConflictError):
            self.consume([{"item_id": tofu.pk, "usage_level": "count", "count": 1}])

    def test_presence_item_is_400(self):
        soy = self.make_item(self.soy, None, 3000)
        with self.assertRaises(ValidationError):
            self.consume([{"item_id": soy.pk, "usage_level": "all"}])

    def test_failure_rolls_back_everything(self):
        # 앞의 두부는 정상, 뒤의 돼지고기에서 실패 → 두부 차감·이벤트도 취소
        tofu = self.make_item(self.tofu, 3, 1800)
        pork = self.make_item(self.pork, 500, 9000)
        self.assertLess(tofu.pk, pork.pk)

        with self.assertRaises(ValidationError):
            self.consume(
                [
                    {"item_id": tofu.pk, "usage_level": "count", "count": 1},
                    {"item_id": pork.pk, "usage_level": "count", "count": 1},
                ]
            )

        tofu.refresh_from_db()
        self.assertEqual(tofu.remaining_quantity, Decimal("3"))
        self.assertFalse(
            InventoryEvent.objects.filter(event_type=InventoryEvent.EventType.CONSUMED).exists()
        )


# 먼저 쓸 재료 규칙 (기능 명세서 INV-04 사례표)
class SelectUseFirstTests(SimpleTestCase):
    TODAY = date(2026, 12, 21)

    # [10, 10, 3] → {1: 12-11, 2: 12-11, 3: 12-18} (group_id는 1부터 순서대로)
    def make_dates(self, days_list):
        return {
            index: self.TODAY - timedelta(days=days)
            for index, days in enumerate(days_list, start=1)
        }

    # [5] → 칩이 하나면 그게 먼저 쓸 재료
    def test_single_chip(self):
        group_dates = self.make_dates([5])
        self.assertEqual(select_use_first(group_dates), {1})

    # [7, 3] → 뽑을 수 1, 가장 오래된 7일째
    def test_basic(self):
        group_dates = self.make_dates([7, 3])
        self.assertEqual(select_use_first(group_dates), {1})

    # [10, 10, 3] → 경계 동점으로 0개가 되어 가장 오래된 날짜 묶음 포함
    def test_tie_at_top_includes_oldest(self):
        group_dates = self.make_dates([10, 10, 3])
        self.assertEqual(select_use_first(group_dates), {1, 2})

    # [4, 4, 4] → 모두 같은 날이면 없음
    def test_all_same_day(self):
        group_dates = self.make_dates([4, 4, 4])
        self.assertEqual(select_use_first(group_dates), set())

    # 10개 → 뽑을 수 3, 경계(5일째) 동점은 통째로 제외
    def test_tie_at_boundary_excluded(self):
        group_dates = self.make_dates([10, 10, 5, 5, 3, 1, 1, 1, 1, 1])
        self.assertEqual(select_use_first(group_dates), {1, 2})

    # 10개 → 뽑을 수 3, 동점 없음
    def test_no_tie(self):
        group_dates = self.make_dates([9, 8, 7, 6, 5, 4, 3, 2, 1, 0])
        self.assertEqual(select_use_first(group_dates), {1, 2, 3})

    # 칩 없음 (양념만 있는 경우는 호출 전에 빠져서 빈 dict)
    def test_empty(self):
        self.assertEqual(select_use_first({}), set())


# 먼저 쓸 재료 그룹 집계 (DB)
class GetUseFirstGroupIdsTests(TestCase):
    """
    그룹별 가장 오래된 active 넣은 날짜로 먼저 쓸 재료를 고르는지 확인합니다.

    - 두부·대파·당근·양파: 일반 재료 그룹
    - 간장: 양념 분류 (SEASONING_CATEGORY)
    """

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="first@example.com", password="pass1234!", nickname="먼저쓰기"
        )
        cls.other = User.objects.create_user(
            email="first-other@example.com", password="pass1234!", nickname="다른사람"
        )
        cls.tofu = cls.make_ingredient("두부", "채소·과일")
        cls.leek = cls.make_ingredient("대파", "채소·과일")
        cls.carrot = cls.make_ingredient("당근", "채소·과일")
        cls.onion = cls.make_ingredient("양파", "채소·과일")
        cls.soy = cls.make_ingredient("간장", SEASONING_CATEGORY)

    @classmethod
    def make_ingredient(cls, name, category):
        # 테스트용 표준 재료 (그룹도 같이 만듦)
        group = IngredientGroup.objects.create(group_name=name, category=category)
        return Ingredient.objects.create(
            group=group,
            ingredient_name=name,
            default_storage=Ingredient.Storage.FRIDGE,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode="count",
            default_unit="개",
            fridge_days=7,
        )

    def make_item(self, ingredient, purchase_date, user=None):
        # 재고 1건 (#49에서 등록 함수가 바뀌면 여기만 고침)
        [item] = create_inventory_items(
            user or self.user,
            [
                {
                    "ingredient": ingredient,
                    "quantity": 1,
                    "unit": ingredient.default_unit,
                    "purchase_date": purchase_date,
                    "storage": Ingredient.Storage.FRIDGE,
                    "price": None,
                }
            ],
        )
        return item

    def test_no_items(self):
        self.assertEqual(get_use_first_group_ids(self.user), set())

    # 두부는 12-01·12-15 → 가장 오래된 12-01로 비교해 대파(12-10)보다 먼저
    def test_uses_oldest_date_in_group(self):
        self.make_item(self.tofu, date(2026, 12, 1))
        self.make_item(self.tofu, date(2026, 12, 15))
        self.make_item(self.leek, date(2026, 12, 10))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 가장 오래된 간장은 빼고 고름
    def test_excludes_seasoning(self):
        self.make_item(self.soy, date(2026, 11, 1))
        self.make_item(self.tofu, date(2026, 12, 1))
        self.make_item(self.leek, date(2026, 12, 10))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 양념만 있으면 없음
    def test_only_seasoning(self):
        self.make_item(self.soy, date(2026, 11, 1))
        self.assertEqual(get_use_first_group_ids(self.user), set())

    # 다 쓴 대파(11-20)는 날짜 계산에서 빠짐
    def test_excludes_inactive_items(self):
        used = self.make_item(self.leek, date(2026, 11, 20))
        used.status = InventoryItem.Status.USED_UP
        used.save(update_fields=["status"])
        self.make_item(self.leek, date(2026, 12, 10))
        self.make_item(self.tofu, date(2026, 12, 1))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 다른 사람의 재고는 보지 않음
    def test_excludes_other_users(self):
        self.make_item(self.leek, date(2026, 11, 1), user=self.other)
        self.make_item(self.leek, date(2026, 12, 10))
        self.make_item(self.tofu, date(2026, 12, 1))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 4개: 기본 0.3 → 2개, params 0.6 → 3개
    def test_ratio_from_score_rule(self):
        for ingredient, day in [
            (self.tofu, 1),
            (self.leek, 2),
            (self.carrot, 3),
            (self.onion, 4),
        ]:
            self.make_item(ingredient, date(2026, 12, day))
        self.assertEqual(
            get_use_first_group_ids(self.user), {self.tofu.group_id, self.leek.group_id}
        )

        rule = ScoreRule.objects.get(code=ScoreRule.Code.EXPIRING_USED)
        rule.params = {**rule.params, "use_first_ratio": 0.6}
        rule.save(update_fields=["params"])
        self.assertEqual(
            get_use_first_group_ids(self.user),
            {self.tofu.group_id, self.leek.group_id, self.carrot.group_id},
        )

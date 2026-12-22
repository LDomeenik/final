"""
재고 기능 테스트입니다. (v2: 넣은 날짜와 있음/없음)
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import time_machine
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from ingredients.models import SEASONING_CATEGORY, Ingredient, IngredientGroup
from scores.models import ScoreRule

from .models import InventoryEvent, InventoryItem
from .services import (
    calculate_revertible_until,
    create_inventory_items,
    get_recently_used_groups,
    get_use_first_group_ids,
    select_use_first,
    set_group_frozen,
)

KST = ZoneInfo("Asia/Seoul")


# 테스트용 표준 재료 (그룹도 같이 만듦, ingredients 컬럼 정리 전이라 필수 값을 채움)
def make_ingredient(name, category="채소·과일"):
    group = IngredientGroup.objects.create(group_name=name, category=category)
    return Ingredient.objects.create(
        group=group,
        ingredient_name=name,
        default_storage=Ingredient.Storage.FRIDGE,
        fridge_days=7,
        expiry_basis=Ingredient.ExpiryBasis.GENERAL,
        quantity_mode=Ingredient.QuantityMode.PRESENCE,
    )


# 재고 등록 서비스
class CreateInventoryItemsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="tester@example.com", password="pass1234!", nickname="테스터"
        )
        cls.egg = make_ingredient("계란", "유제품·계란")
        cls.tofu = make_ingredient("두부", "가공식품")

    # 오늘을 12/10(한국 시간)로 고정
    @time_machine.travel("2026-12-10 12:00 +0900")
    def test_재고와_created_이벤트를_함께_만듦(self):
        # 넣은 날짜 12/5 (등록일 12/10과 다르게 해서 이벤트 날짜가 오늘 기준인지 확인)
        [item] = create_inventory_items(
            self.user, [{"ingredient": self.egg, "purchase_date": date(2026, 12, 5)}]
        )

        self.assertEqual(item.user, self.user)
        self.assertEqual(item.purchase_date, date(2026, 12, 5))
        self.assertEqual(item.status, InventoryItem.Status.ACTIVE)
        self.assertIsNone(item.capture_item)

        # 이벤트: 정확히 1건 (아니면 get()에서 오류)
        event = item.events.get()
        self.assertEqual(event.event_type, InventoryEvent.EventType.CREATED)
        self.assertEqual(event.effective_date, date(2026, 12, 10))

    def test_같은_재료를_다시_넣으면_새_행(self):
        data = {"ingredient": self.egg, "purchase_date": date(2026, 12, 1)}

        create_inventory_items(self.user, [data])
        create_inventory_items(self.user, [data])

        self.assertEqual(InventoryItem.objects.filter(ingredient=self.egg).count(), 2)

    def test_한_건이라도_실패하면_전부_저장하지_않음(self):
        # 두 번째 건은 넣은 날짜가 없음 (serializer를 거치지 않아 DB에서 실패)
        items = [
            {"ingredient": self.egg, "purchase_date": date(2026, 12, 1)},
            {"ingredient": self.tofu, "purchase_date": None},
        ]

        with self.assertRaises(IntegrityError):
            create_inventory_items(self.user, items)

        self.assertEqual(InventoryItem.objects.count(), 0)
        self.assertEqual(InventoryEvent.objects.count(), 0)


# 재료 직접 추가 API (POST /api/v1/inventory-items/)
@time_machine.travel("2026-12-10 12:00 +0900")
class InventoryItemCreateAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="api@example.com", password="pass1234!", nickname="API테스터"
        )
        cls.egg = make_ingredient("계란", "유제품·계란")
        cls.green_onion = make_ingredient("대파")
        cls.url = reverse("inventory_item_list")

    def setUp(self):
        # 로그인한 상태로 요청 (인증 방식과 상관없이 이 테스트는 그대로)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_정상이면_201과_내_재료_형식으로_응답(self):
        body = {
            "items": [
                {"ingredient_id": self.green_onion.pk, "purchase_date": "2026-12-08"},
                {"ingredient_id": self.egg.pk},
            ]
        }

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 201)
        created = response.json()["created_items"]
        self.assertEqual(
            created[0]["ingredient"],
            {
                "ingredient_id": self.green_onion.pk,
                "ingredient_name": "대파",
                "group_id": self.green_onion.group_id,
                "group_name": "대파",
                "category": "채소·과일",
                "icon": None,
            },
        )
        self.assertEqual(created[0]["purchase_date"], "2026-12-08")
        self.assertEqual(created[1]["purchase_date"], "2026-12-10")  # 생략하면 오늘
        self.assertFalse(created[0]["is_use_first"])  # 추가 응답에서는 계산하지 않음
        self.assertFalse(created[0]["is_sharing"])

    def test_v1_필드가_와도_무시하고_저장(self):
        # 이전 화면(재료 넣기 창)이 보내는 수량·가격·보관 위치는 400이 아니라 무시
        body = {
            "items": [
                {
                    "ingredient_id": self.egg.pk,
                    "quantity": 10,
                    "unit": "개",
                    "price": 5000,
                    "storage": "freezer",
                }
            ]
        }

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(InventoryItem.objects.filter(user=self.user).count(), 1)

    def test_검증_오류면_400과_항목_위치로_응답하고_아무것도_저장하지_않음(self):
        body = {
            "items": [
                {"ingredient_id": self.green_onion.pk},
                {"ingredient_id": self.egg.pk, "purchase_date": "2026-12-11"},  # 내일
                {"ingredient_id": 999999},
            ]
        }

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 400)
        error = response.json()["error"]
        self.assertEqual(error["code"], "validation_error")
        self.assertEqual(set(error["fields"]), {"items.1.purchase_date", "items.2.ingredient_id"})
        self.assertEqual(InventoryItem.objects.count(), 0)  # 0번 항목도 저장되지 않음

    def test_빈_목록이면_400(self):
        response = self.client.post(self.url, {"items": []}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.json()["error"]["fields"])

    def test_21건이면_400(self):
        body = {"items": [{"ingredient_id": self.egg.pk}] * 21}

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.json()["error"]["fields"])
        self.assertEqual(InventoryItem.objects.count(), 0)

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)
        body = {"items": [{"ingredient_id": self.egg.pk}]}

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")


# 내 재료 조회 API (GET /api/v1/inventory-items/)
class InventoryItemListAPITests(TestCase):
    """
    넣은 날짜 오래된 순 → 그룹명 가나다순 → item_id 순으로 내 active 재고만 응답하는지 확인합니다.

    - 대파 12/05, 계란 12/05, 계란 12/08, 두부 12/01 → 두부, 계란, 대파, 계란(12/08)
    - 등록 취소·다 쓴 재고, 다른 사용자 재고 → 나오면 안 됨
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
        cls.egg = make_ingredient("계란", "유제품·계란")
        cls.green_onion = make_ingredient("대파")
        cls.tofu = make_ingredient("두부", "가공식품")

        cls.onion_1205 = cls.make_item(cls.user, cls.green_onion, date(2026, 12, 5))
        cls.egg_1205 = cls.make_item(cls.user, cls.egg, date(2026, 12, 5))
        cls.egg_1208 = cls.make_item(cls.user, cls.egg, date(2026, 12, 8))
        cls.tofu_1201 = cls.make_item(cls.user, cls.tofu, date(2026, 12, 1))
        cls.cancelled = cls.make_item(
            cls.user, cls.tofu, date(2026, 11, 1), status=InventoryItem.Status.CANCELLED
        )
        cls.used = cls.make_item(
            cls.user, cls.egg, date(2026, 11, 1), status=InventoryItem.Status.USED_UP
        )
        cls.others = cls.make_item(cls.other, cls.egg, date(2026, 11, 1))

        cls.url = reverse("inventory_item_list")

    @classmethod
    def make_item(cls, user, ingredient, purchase_date, **extra):
        # 테스트용 재고 1건 (이벤트 없이 행만)
        return InventoryItem.objects.create(
            user=user, ingredient=ingredient, purchase_date=purchase_date, **extra
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_내_active_재고만_넣은_날짜_순으로_응답(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        ids = [row["item_id"] for row in response.json()["results"]]
        # 같은 12/05는 그룹명 가나다순 (계란 → 대파)
        self.assertEqual(
            ids, [self.tofu_1201.pk, self.egg_1205.pk, self.onion_1205.pk, self.egg_1208.pk]
        )

    def test_요약은_active_건수(self):
        response = self.client.get(self.url)

        self.assertEqual(response.json()["summary"], {"total_count": 4})

    def test_재고가_없으면_빈_목록과_0(self):
        empty_user = get_user_model().objects.create_user(
            email="empty@example.com", password="pass1234!", nickname="빈냉장고"
        )
        self.client.force_authenticate(user=empty_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"summary": {"total_count": 0}, "results": [], "recently_used": []}
        )

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")

    # 그룹 3개(두부 12/01, 계란·대파 12/05) → 상위 1개 = 두부, 계란은 2건 모두 false
    def test_먼저_쓸_재료_표시(self):
        rows = self.client.get(self.url).json()["results"]

        use_first = {row["item_id"]: row["is_use_first"] for row in rows}
        self.assertEqual(
            use_first,
            {
                self.tofu_1201.pk: True,
                self.egg_1205.pk: False,
                self.onion_1205.pk: False,
                self.egg_1208.pk: False,
            },
        )
        self.assertEqual(rows[0]["ingredient"]["category"], "가공식품")

    def test_재고_수와_상관없이_쿼리_수가_같음(self):
        # 목록 1 + 먼저 쓸 재료(비율 1 + 집계 1) + 나눔 중 1 + 빈 칩 1 (재료·그룹은 JOIN, N+1 방지)
        with self.assertNumQueries(5):
            self.client.get(self.url)

        for day in range(14, 19):
            self.make_item(self.user, self.egg, date(2026, 12, day))

        with self.assertNumQueries(5):
            self.client.get(self.url)


# 빈 칩 (최근 14일 안에 다 쓴 재료 그룹)
class GetRecentlyUsedGroupsTests(TestCase):
    """
    기준 날짜 2026-12-21, 오늘 포함 14일(12-08 ~ 12-21) 안에 없음 처리된 그룹만 나오는지
    확인합니다.
    """

    TODAY = date(2026, 12, 21)

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="empty-chip@example.com", password="pass1234!", nickname="빈칩"
        )
        cls.other = User.objects.create_user(
            email="empty-chip-other@example.com", password="pass1234!", nickname="다른사람"
        )
        cls.tofu = make_ingredient("두부", "가공식품")
        cls.leek = make_ingredient("대파")
        cls.milk = make_ingredient("우유", "유제품·계란")

    def finish(self, ingredient, day, event_type="used_up", user=None):
        # 그날 정오에 없음 처리된 재고 1건 (재고 행 + 처리 이벤트, created 이벤트는 생략)
        with time_machine.travel(
            datetime(day.year, day.month, day.day, 12, tzinfo=KST), tick=False
        ):
            item = InventoryItem.objects.create(
                user=user or self.user,
                ingredient=ingredient,
                purchase_date=date(2026, 11, 1),
                status=InventoryItem.Status.USED_UP,
            )
            InventoryEvent.objects.create(item=item, event_type=event_type, effective_date=day)
        return item

    def group_ids(self):
        return [group.group_id for group in get_recently_used_groups(self.user, today=self.TODAY)]

    def test_최근_처리_순(self):
        self.finish(self.tofu, date(2026, 12, 15))
        self.finish(self.leek, date(2026, 12, 20), event_type="consumed")
        self.finish(self.milk, date(2026, 12, 18), event_type="turned_off")

        self.assertEqual(
            self.group_ids(), [self.leek.group_id, self.milk.group_id, self.tofu.group_id]
        )

    def test_오늘_포함_14일까지(self):
        self.finish(self.tofu, date(2026, 12, 8))  # 14일째 → 포함
        self.finish(self.leek, date(2026, 12, 7))  # 15일째 → 제외

        self.assertEqual(self.group_ids(), [self.tofu.group_id])

    def test_보관_중인_건이_있으면_빈_칩이_아님(self):
        self.finish(self.tofu, date(2026, 12, 20))
        InventoryItem.objects.create(
            user=self.user, ingredient=self.tofu, purchase_date=date(2026, 12, 21)
        )

        self.assertEqual(self.group_ids(), [])

    def test_등록_이벤트는_없음_처리가_아님(self):
        item = InventoryItem.objects.create(
            user=self.user,
            ingredient=self.tofu,
            purchase_date=date(2026, 12, 20),
            status=InventoryItem.Status.CANCELLED,
        )
        InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.CREATED,
            effective_date=date(2026, 12, 20),
        )

        self.assertEqual(self.group_ids(), [])

    def test_다른_사람의_재고는_보지_않음(self):
        self.finish(self.tofu, date(2026, 12, 20), user=self.other)

        self.assertEqual(self.group_ids(), [])

    def test_여러_건이어도_그룹_하나(self):
        self.finish(self.tofu, date(2026, 12, 10))
        self.finish(self.tofu, date(2026, 12, 19))

        [group] = get_recently_used_groups(self.user, today=self.TODAY)
        self.assertEqual(group.group_id, self.tofu.group_id)
        # 마지막 처리 시각은 두 건 중 늦은 12-19 정오
        self.assertEqual(group.last_used_at, datetime(2026, 12, 19, 12, tzinfo=KST))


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
    그룹별 기준일(가장 오래된 active 넣은 날짜 + 보관 기준 일수)로 고르는지 확인합니다.
    일수를 정하지 않은 그룹은 모두 기본값이라 넣은 날짜 순서와 같음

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
        cls.tofu = make_ingredient("두부", "채소·과일")
        cls.leek = make_ingredient("대파", "채소·과일")
        cls.carrot = make_ingredient("당근", "채소·과일")
        cls.onion = make_ingredient("양파", "채소·과일")
        cls.soy = make_ingredient("간장", SEASONING_CATEGORY)

    def make_item(self, ingredient, purchase_date, user=None):
        # 재고 1건 (실제 등록 함수로, created 이벤트 포함)
        [item] = create_inventory_items(
            user or self.user, [{"ingredient": ingredient, "purchase_date": purchase_date}]
        )
        return item

    def set_keep_days(self, ingredient, days):
        ingredient.group.keep_days = days
        ingredient.group.save(update_fields=["keep_days"])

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

    # 보관 기준 일수: 김치(35일)를 3일 먼저 넣어도 우유(7일)가 먼저
    def test_keep_days_changes_order(self):
        self.set_keep_days(self.tofu, 35)
        self.set_keep_days(self.leek, 7)
        self.make_item(self.tofu, date(2026, 12, 18))
        self.make_item(self.leek, date(2026, 12, 21))
        self.assertEqual(get_use_first_group_ids(self.user), {self.leek.group_id})

    # 오래가는 재료도 오래 두면 결국 먼저 쓸 재료 (11-01 + 35일 < 12-21 + 7일)
    def test_long_keeping_item_comes_up_eventually(self):
        self.set_keep_days(self.tofu, 35)
        self.set_keep_days(self.leek, 7)
        self.make_item(self.tofu, date(2026, 11, 1))
        self.make_item(self.leek, date(2026, 12, 21))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 같은 날 넣어도 일수가 다르면 짧은 쪽, 모두 같으면 없음
    def test_same_purchase_date(self):
        for ingredient in (self.tofu, self.leek, self.carrot):
            self.make_item(ingredient, date(2026, 12, 21))
        self.assertEqual(get_use_first_group_ids(self.user), set())

        self.set_keep_days(self.leek, 3)
        self.assertEqual(get_use_first_group_ids(self.user), {self.leek.group_id})

    # 얼린 돼지고기(3일 → 90일)는 우유(7일)보다 뒤, 녹이면 다시 먼저
    def test_frozen_item_moves_back(self):
        self.set_keep_days(self.tofu, 3)
        self.set_keep_days(self.leek, 7)
        self.make_item(self.tofu, date(2026, 12, 21))
        self.make_item(self.leek, date(2026, 12, 21))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

        set_group_frozen(self.user, self.tofu.group, True)
        self.assertEqual(get_use_first_group_ids(self.user), {self.leek.group_id})

        set_group_frozen(self.user, self.tofu.group, False)
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 얼린 건이 더 오래됐어도, 새로 산 냉장 건의 기준일로 비교
    def test_frozen_and_fresh_lots_in_group(self):
        self.set_keep_days(self.tofu, 3)
        self.set_keep_days(self.leek, 7)
        self.make_item(self.tofu, date(2026, 12, 1))
        set_group_frozen(self.user, self.tofu.group, True)
        self.make_item(self.leek, date(2026, 12, 20))
        self.assertEqual(get_use_first_group_ids(self.user), {self.leek.group_id})

        self.make_item(self.tofu, date(2026, 12, 21))
        self.assertEqual(get_use_first_group_ids(self.user), {self.tofu.group_id})

    # 원래 90일보다 긴 재료(180일)는 얼려도 짧아지지 않음 (90일이 되면 두부가 뽑힘)
    def test_frozen_does_not_shorten_keep_days(self):
        self.set_keep_days(self.tofu, 180)
        self.set_keep_days(self.leek, 120)
        self.make_item(self.tofu, date(2026, 12, 21))
        self.make_item(self.leek, date(2026, 12, 21))
        set_group_frozen(self.user, self.tofu.group, True)
        self.assertEqual(get_use_first_group_ids(self.user), {self.leek.group_id})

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


# 재료 추가 group_id (빈 칩 다시 추가·그룹 검색 추가)
@time_machine.travel("2026-12-21 12:00 +0900", tick=False)
class InventoryItemCreateByGroupAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="group-add@example.com", password="pass1234!", nickname="그룹추가"
        )
        cls.milk = make_ingredient("우유", "유제품·계란")
        # 같은 그룹의 다른 표준 재료 (대표 재료가 아님)
        cls.low_fat = Ingredient.objects.create(
            group=cls.milk.group,
            ingredient_name="저지방우유",
            default_storage=Ingredient.Storage.FRIDGE,
            fridge_days=7,
            expiry_basis=Ingredient.ExpiryBasis.GENERAL,
            quantity_mode=Ingredient.QuantityMode.PRESENCE,
        )
        cls.url = reverse("inventory_item_list")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_group_id면_그룹과_같은_이름의_재료로_저장(self):
        response = self.client.post(
            self.url, {"items": [{"group_id": self.milk.group_id}]}, format="json"
        )

        self.assertEqual(response.status_code, 201)
        [created] = response.json()["created_items"]
        self.assertEqual(created["ingredient"]["ingredient_id"], self.milk.pk)
        self.assertEqual(created["purchase_date"], "2026-12-21")

    def test_응답에_등록_이벤트와_되돌리기_시각(self):
        response = self.client.post(
            self.url, {"items": [{"group_id": self.milk.group_id}]}, format="json"
        )

        data = response.json()
        event = InventoryEvent.objects.get(event_type=InventoryEvent.EventType.CREATED)
        self.assertEqual(data["created_items"][0]["event_id"], event.event_id)
        self.assertEqual(data["revertible_until"], "2026-12-22T12:00:00+09:00")

    def test_group_id와_ingredient_id를_둘_다_보내면_400(self):
        body = {"items": [{"group_id": self.milk.group_id, "ingredient_id": self.milk.pk}]}

        response = self.client.post(self.url, body, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items.0.group_id", response.json()["error"]["fields"])

    def test_둘_다_없으면_400(self):
        response = self.client.post(self.url, {"items": [{}]}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items.0.group_id", response.json()["error"]["fields"])

    def test_없는_그룹이면_400(self):
        response = self.client.post(self.url, {"items": [{"group_id": 999999}]}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("items.0.group_id", response.json()["error"]["fields"])


# 칩 처리 API 공통 준비 (칩 끄기·1건 다 씀·되돌리기)
class ChipActionTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="chip@example.com", password="pass1234!", nickname="칩주인"
        )
        cls.other = User.objects.create_user(
            email="chip-other@example.com", password="pass1234!", nickname="다른사람"
        )
        cls.tofu = make_ingredient("두부", "가공식품")
        cls.egg = make_ingredient("계란", "유제품·계란")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def make_item(self, ingredient, purchase_date, user=None):
        # 실제 등록 함수로 (created 이벤트 포함)
        [item] = create_inventory_items(
            user or self.user, [{"ingredient": ingredient, "purchase_date": purchase_date}]
        )
        return item


# 칩 끄기 API (POST /api/v1/inventory-items/turn-off/)
@time_machine.travel("2026-12-21 12:00 +0900", tick=False)
class TurnOffAPITests(ChipActionTestBase):
    url = reverse("inventory_item_turn_off")

    def test_그룹의_active_건을_전부_없음_처리(self):
        first = self.make_item(self.tofu, date(2026, 12, 10))
        second = self.make_item(self.tofu, date(2026, 12, 15))
        egg = self.make_item(self.egg, date(2026, 12, 10))

        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual([row["item_id"] for row in data["turned_off"]], [first.pk, second.pk])
        self.assertEqual(data["message"], "두부 없음 처리")
        self.assertIsNone(data["score"])
        self.assertEqual(data["revertible_until"], "2026-12-22T12:00:00+09:00")

        for item in (first, second):
            item.refresh_from_db()
            self.assertEqual(item.status, InventoryItem.Status.USED_UP)
            self.assertEqual(item.events.last().event_type, InventoryEvent.EventType.TURNED_OFF)
        egg.refresh_from_db()
        self.assertEqual(egg.status, InventoryItem.Status.ACTIVE)  # 다른 그룹은 그대로

    def test_끄고_나면_빈_칩이_됨(self):
        self.make_item(self.tofu, date(2026, 12, 10))

        self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        response = self.client.get(reverse("inventory_item_list"))
        self.assertEqual(
            [group["group_id"] for group in response.json()["recently_used"]],
            [self.tofu.group_id],
        )

    def test_active_건이_없으면_409(self):
        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "conflict")

    def test_다른_사람의_재고는_끄지_않음(self):
        others = self.make_item(self.tofu, date(2026, 12, 10), user=self.other)

        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.status_code, 409)
        others.refresh_from_db()
        self.assertEqual(others.status, InventoryItem.Status.ACTIVE)

    def test_group_id가_없으면_400(self):
        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("group_id", response.json()["error"]["fields"])

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.status_code, 401)


# 1건 다 씀 API (POST /api/v1/inventory-items/use-oldest/)
@time_machine.travel("2026-12-21 12:00 +0900", tick=False)
class UseOldestAPITests(ChipActionTestBase):
    url = reverse("inventory_item_use_oldest")

    def test_가장_오래된_건부터_다_씀(self):
        newer = self.make_item(self.tofu, date(2026, 12, 15))
        older = self.make_item(self.tofu, date(2026, 12, 10))

        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["item_id"], older.pk)
        self.assertEqual(data["status"], "used_up")
        self.assertEqual(data["remaining_lot_cnt"], 1)
        self.assertEqual(data["message"], "두부 1건 다 씀")
        self.assertIsNone(data["score"])

        older.refresh_from_db()
        newer.refresh_from_db()
        self.assertEqual(older.status, InventoryItem.Status.USED_UP)
        self.assertEqual(newer.status, InventoryItem.Status.ACTIVE)
        self.assertEqual(older.events.last().event_type, InventoryEvent.EventType.USED_UP)

    # 얼린 건이 더 오래됐어도 얼리지 않은 건부터, 얼린 건만 남으면 얼린 건
    def test_fresh_lot_first(self):
        frozen = self.make_item(self.tofu, date(2026, 12, 1))
        InventoryItem.objects.filter(pk=frozen.pk).update(is_frozen=True)
        self.make_item(self.tofu, date(2026, 12, 20))
        fresh = self.make_item(self.tofu, date(2026, 12, 15))

        used = [
            self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json").json()
            for _ in range(3)
        ]

        self.assertEqual(used[0]["item_id"], fresh.pk)
        self.assertEqual(used[2]["item_id"], frozen.pk)

    def test_같은_날이면_먼저_넣은_건(self):
        first = self.make_item(self.tofu, date(2026, 12, 10))
        self.make_item(self.tofu, date(2026, 12, 10))

        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.json()["item_id"], first.pk)

    def test_마지막_건이면_남은_건수_0(self):
        self.make_item(self.tofu, date(2026, 12, 10))

        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.json()["remaining_lot_cnt"], 0)

    def test_active_건이_없으면_409(self):
        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")

        self.assertEqual(response.status_code, 409)


# 얼림 표시·해제 API (POST /api/v1/inventory-items/set-frozen/)
class SetFrozenAPITests(ChipActionTestBase):
    url = "/api/v1/inventory-items/set-frozen/"

    def set_frozen(self, is_frozen):
        return self.client.post(
            self.url, {"group_id": self.tofu.group_id, "is_frozen": is_frozen}, format="json"
        )

    # 그룹의 보관 중인 건 전부 바뀌고, 다른 그룹·다 쓴 건은 그대로, 이벤트는 늘지 않음
    def test_sets_all_active_lots(self):
        used = self.make_item(self.tofu, date(2026, 12, 1))
        used.status = InventoryItem.Status.USED_UP
        used.save(update_fields=["status"])
        self.make_item(self.tofu, date(2026, 12, 10))
        self.make_item(self.tofu, date(2026, 12, 15))
        self.make_item(self.egg, date(2026, 12, 10))
        event_cnt = InventoryEvent.objects.count()

        response = self.set_frozen(True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"group_id": self.tofu.group_id, "is_frozen": True, "lot_cnt": 2}
        )
        results = self.client.get(reverse("inventory_item_list")).json()["results"]
        frozen = [(row["ingredient"]["group_name"], row["is_frozen"]) for row in results]
        self.assertCountEqual(frozen, [("두부", True), ("두부", True), ("계란", False)])
        used.refresh_from_db()
        self.assertFalse(used.is_frozen)
        self.assertEqual(InventoryEvent.objects.count(), event_cnt)

    # 같은 요청을 두 번 보내도 결과가 같고, false로 녹임
    def test_repeat_and_thaw(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        self.set_frozen(True)
        self.assertEqual(self.set_frozen(True).status_code, 200)
        item.refresh_from_db()
        self.assertTrue(item.is_frozen)

        self.set_frozen(False)
        item.refresh_from_db()
        self.assertFalse(item.is_frozen)

    # 얼린 재료를 없음 처리했다가 되돌리면 얼린 상태 그대로
    def test_revert_keeps_frozen(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        self.set_frozen(True)
        turned_off = self.client.post(
            reverse("inventory_item_turn_off"), {"group_id": self.tofu.group_id}, format="json"
        ).json()["turned_off"]
        self.client.post(
            reverse("inventory_event_revert"),
            {"event_ids": [row["event_id"] for row in turned_off]},
            format="json",
        )
        item.refresh_from_db()
        self.assertEqual((item.status, item.is_frozen), (InventoryItem.Status.ACTIVE, True))

    # 보관 중인 내 건이 없으면 409 (다른 사람 재고는 바꾸지 않음)
    def test_no_active_lot(self):
        others = self.make_item(self.tofu, date(2026, 12, 10), user=self.other)
        self.assertEqual(self.set_frozen(True).status_code, 409)
        others.refresh_from_db()
        self.assertFalse(others.is_frozen)

    # is_frozen은 필수, 로그인 필요
    def test_invalid_requests(self):
        response = self.client.post(self.url, {"group_id": self.tofu.group_id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("is_frozen", response.json()["error"]["fields"])

        self.client.force_authenticate(user=None)
        self.assertEqual(self.set_frozen(True).status_code, 401)


# 칩 처리 되돌리기 API (POST /api/v1/inventory-events/revert/)
class RevertEventsAPITests(ChipActionTestBase):
    url = reverse("inventory_event_revert")

    def turn_off(self, group_id):
        return self.client.post(
            reverse("inventory_item_turn_off"), {"group_id": group_id}, format="json"
        ).json()

    def revert(self, event_ids):
        return self.client.post(self.url, {"event_ids": event_ids}, format="json")

    def test_칩_끄기를_되돌리면_같은_행이_원래_날짜로_active(self):
        first = self.make_item(self.tofu, date(2026, 12, 10))
        second = self.make_item(self.tofu, date(2026, 12, 15))
        event_ids = [row["event_id"] for row in self.turn_off(self.tofu.group_id)["turned_off"]]

        response = self.revert(event_ids)

        self.assertEqual(response.status_code, 200)
        reverted = response.json()["reverted"]
        self.assertEqual([row["event_id"] for row in reverted], event_ids)
        self.assertEqual({row["item_status"] for row in reverted}, {"active"})
        for item, day in ((first, date(2026, 12, 10)), (second, date(2026, 12, 15))):
            item.refresh_from_db()
            self.assertEqual(item.status, InventoryItem.Status.ACTIVE)
            self.assertEqual(item.purchase_date, day)
            last = item.events.last()
            self.assertEqual(last.event_type, InventoryEvent.EventType.REVERTED)
            self.assertIn(last.reverted_event_id, event_ids)

    def test_1건_다_씀_되돌리기(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        data = self.client.post(
            reverse("inventory_item_use_oldest"), {"group_id": self.tofu.group_id}, format="json"
        ).json()

        response = self.revert([data["event_id"]])

        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        self.assertEqual(item.status, InventoryItem.Status.ACTIVE)

    def test_빈_칩_추가를_되돌리면_등록_취소(self):
        data = self.client.post(
            reverse("inventory_item_list"),
            {"items": [{"group_id": self.tofu.group_id}]},
            format="json",
        ).json()
        [created] = data["created_items"]

        response = self.revert([created["event_id"]])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reverted"][0]["item_status"], "cancelled")
        self.assertFalse(InventoryItem.objects.filter(status=InventoryItem.Status.ACTIVE).exists())

    def test_24시간이_지나면_409(self):
        with time_machine.travel("2026-12-20 10:00 +0900", tick=False):
            self.make_item(self.tofu, date(2026, 12, 10))
            event_ids = [row["event_id"] for row in self.turn_off(self.tofu.group_id)["turned_off"]]

        with time_machine.travel("2026-12-21 10:00:01 +0900", tick=False):
            response = self.revert(event_ids)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "revert_not_allowed")

    def test_두_번_되돌리면_409(self):
        self.make_item(self.tofu, date(2026, 12, 10))
        event_ids = [row["event_id"] for row in self.turn_off(self.tofu.group_id)["turned_off"]]
        self.revert(event_ids)

        response = self.revert(event_ids)

        self.assertEqual(response.status_code, 409)

    def test_이후에_다른_처리가_있으면_409(self):
        # 등록 → 칩 끄기 순서에서 등록 이벤트를 되돌리려 하면 거부
        item = self.make_item(self.tofu, date(2026, 12, 10))
        created_id = item.events.get(event_type=InventoryEvent.EventType.CREATED).event_id
        self.turn_off(self.tofu.group_id)

        response = self.revert([created_id])

        self.assertEqual(response.status_code, 409)

    def test_점수가_걸린_처리는_409(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        item.status = InventoryItem.Status.USED_UP
        item.save(update_fields=["status"])
        consumed = InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.CONSUMED,
            effective_date=date(2026, 12, 21),
        )

        response = self.revert([consumed.event_id])

        self.assertEqual(response.status_code, 409)

    def test_하나라도_안_되면_전부_되돌리지_않음(self):
        tofu = self.make_item(self.tofu, date(2026, 12, 10))
        tofu_events = [row["event_id"] for row in self.turn_off(self.tofu.group_id)["turned_off"]]
        egg = self.make_item(self.egg, date(2026, 12, 10))
        egg_created = egg.events.get().event_id
        self.turn_off(self.egg.group_id)  # 계란 등록 이벤트는 이제 되돌릴 수 없음

        response = self.revert([*tofu_events, egg_created])

        self.assertEqual(response.status_code, 409)
        tofu.refresh_from_db()
        self.assertEqual(tofu.status, InventoryItem.Status.USED_UP)  # 두부도 그대로

    def test_다른_사람의_이벤트면_404(self):
        others = self.make_item(self.tofu, date(2026, 12, 10), user=self.other)

        response = self.revert([others.events.get().event_id])

        self.assertEqual(response.status_code, 404)

    def test_비었거나_중복이면_400(self):
        self.assertEqual(self.revert([]).status_code, 400)
        self.assertEqual(self.revert([1, 1]).status_code, 400)

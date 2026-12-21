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
        # 목록 1 + 먼저 쓸 재료(비율 1 + 집계 1) + 빈 칩 1 (재료·그룹은 JOIN, N+1 방지)
        with self.assertNumQueries(4):
            self.client.get(self.url)

        for day in range(14, 19):
            self.make_item(self.user, self.egg, date(2026, 12, day))

        with self.assertNumQueries(4):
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

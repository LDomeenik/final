"""
레시피 추천(REC-01) 테스트입니다.
세 묶음 나누기, 뒤로 미루기, 저장과 응답, 시간대를 확인합니다.
"""

import uuid
from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from ingredients.models import SEASONING_CATEGORY, Ingredient, IngredientGroup
from inventory.models import InventoryItem

from .models import (
    Recipe,
    RecipeCompletion,
    RecipeIngredient,
    RecommendationImpression,
    RecommendationRequest,
)
from .recommendation_services import get_meal_slot, search_candidates


# 테스트용 재료 그룹
def make_group(name, category="채소·과일"):
    return IngredientGroup.objects.create(group_name=name, category=category)


# 테스트용 재고 한 건 (넣은 날짜 지정)
def add_stock(user, group, purchase_date):
    ingredient = Ingredient.objects.create(
        group=group,
        ingredient_name=f"{group.group_name} {user.nickname}",
        default_storage="fridge",
        expiry_basis="general",
        quantity_mode="presence",
    )
    return InventoryItem.objects.create(
        user=user, ingredient=ingredient, purchase_date=purchase_date
    )


# 테스트용 추천 후보 레시피 (groups: 재료 그룹 목록, 양념 그룹은 양념으로 넣음)
def make_recipe(name, groups, extra_names=()):
    recipe = Recipe.objects.create(source="public", recipe_name=name, is_recommendable=True)
    order = 0
    for group in groups:
        order += 1
        RecipeIngredient.objects.create(
            recipe=recipe,
            group=group,
            raw_text=group.group_name,
            ingredient_name=group.group_name,
            is_seasoning=group.category == SEASONING_CATEGORY,
            match_source="llm",
            sort_order=order,
        )
    for name in extra_names:
        order += 1
        RecipeIngredient.objects.create(
            recipe=recipe,
            raw_text=name,
            ingredient_name=name,
            match_source="llm",
            sort_order=order,
        )
    return recipe


# 공통 준비: 두부(오래됨)·양파·계란 보유, 간장은 양념
class RecommendationTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="rec@example.com", password="pass1234!", nickname="추천"
        )
        cls.tofu = make_group("두부", "가공식품")
        cls.onion = make_group("양파")
        cls.egg = make_group("계란", "유제품·계란")
        cls.carrot = make_group("당근")
        cls.beef = make_group("소고기", "육류")
        cls.soy = make_group("간장", SEASONING_CATEGORY)

        # 칩 3개의 30%는 1개 → 가장 오래된 두부가 먼저 쓸 재료
        add_stock(cls.user, cls.tofu, date(2026, 12, 10))
        add_stock(cls.user, cls.onion, date(2026, 12, 18))
        add_stock(cls.user, cls.egg, date(2026, 12, 20))

        # use_first: 두부를 쓰고 부족 0개 (간장은 없어도 양념이라 세지 않음)
        cls.tofu_jorim = make_recipe("두부조림", [cls.tofu, cls.onion, cls.soy])
        # use_first: 두부를 쓰고 부족 1개
        cls.tofu_soup = make_recipe("두부당근국", [cls.tofu, cls.carrot])
        # ready_now: 먼저 쓸 재료 없이 모두 보유 (물은 세지 않음)
        cls.egg_roll = make_recipe("계란말이", [cls.egg, cls.onion], ["물"])
        cls.egg_fry = make_recipe("계란프라이", [cls.egg])
        # one_more: 부족 1개 (그룹 없는 재료)
        cls.onion_salad = make_recipe("양파샐러드", [cls.onion], ["곤약"])
        # 제외: 부족 2개 / 보유 0개 / 추천 후보 아님 / 삭제됨
        cls.bulgogi = make_recipe("불고기", [cls.onion, cls.beef, cls.carrot])
        cls.carrot_juice = make_recipe("당근주스", [cls.carrot])
        cls.hidden = make_recipe("후보 아닌 계란찜", [cls.egg])
        cls.hidden.is_recommendable = False
        cls.hidden.save()
        cls.deleted = make_recipe("삭제된 계란국", [cls.egg])
        cls.deleted.is_active = False
        cls.deleted.save()

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = reverse("recommendation_create")


# 재료 겹침 검색과 세 묶음 나누기
class SearchCandidatesTests(RecommendationTestBase):
    def search(self, pushed_back_ids=()):
        owned = {self.tofu.group_id, self.onion.group_id, self.egg.group_id}
        use_first = {self.tofu.group_id}
        return search_candidates(owned, use_first, set(pushed_back_ids))

    def test_세_묶음으로_나누고_한_레시피는_한_묶음에만(self):
        sections = self.search()

        self.assertEqual(sections["use_first"], [self.tofu_jorim, self.tofu_soup])
        self.assertEqual(sections["ready_now"], [self.egg_roll, self.egg_fry])
        self.assertEqual(sections["one_more"], [self.onion_salad])

    def test_부족_재료와_먼저_쓸_재료_수를_붙임(self):
        sections = self.search()

        soup = sections["use_first"][1]
        self.assertEqual(soup.owned_cnt, 1)
        self.assertEqual(soup.total_cnt, 2)
        self.assertEqual(soup.missing_cnt, 1)
        self.assertEqual(soup.use_first_used_cnt, 1)

    def test_뒤로_미룰_레시피는_묶음_안에서_맨_뒤(self):
        sections = self.search([self.egg_roll.recipe_id])

        self.assertEqual(sections["ready_now"], [self.egg_fry, self.egg_roll])

    def test_먼저_쓸_재료가_없으면_보유_기준으로만_나눔(self):
        owned = {self.tofu.group_id, self.onion.group_id, self.egg.group_id}

        sections = search_candidates(owned, set(), set())

        self.assertEqual(sections["use_first"], [])
        self.assertEqual(sections["ready_now"], [self.tofu_jorim, self.egg_roll, self.egg_fry])
        self.assertEqual(sections["one_more"], [self.tofu_soup, self.onion_salad])


# POST /recommendations/
class RecommendationCreateTests(RecommendationTestBase):
    def test_묶음별_추천과_기본_문구를_응답(self):
        response = self.client.post(self.url, {"trigger": "home"}, format="json")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "fallback")
        self.assertEqual(data["basis"], "use_first")
        self.assertFalse(data["cache_hit"])
        self.assertEqual(
            data["use_first_groups"],
            [{"group_id": self.tofu.group_id, "group_name": "두부", "purchase_date": "2026-12-10"}],
        )

        names = []
        for card in data["recipes"]:
            names.append((card["section"], card["rank"], card["recipe"]["recipe_name"]))
        self.assertEqual(
            names,
            [
                ("use_first", 1, "두부조림"),
                ("use_first", 2, "두부당근국"),
                ("ready_now", 1, "계란말이"),
                ("ready_now", 2, "계란프라이"),
                ("one_more", 1, "양파샐러드"),
            ],
        )

        first = data["recipes"][0]
        self.assertEqual(first["reason"], "먼저 쓸 재료를 쓸 수 있는 레시피예요.")
        self.assertEqual(first["use_first_used_cnt"], 1)
        self.assertEqual(first["owned_cnt"], 2)
        self.assertEqual(first["total_cnt"], 2)
        self.assertEqual(first["missing_groups"], [])
        self.assertEqual(
            first["used_groups"],
            [
                {"group_id": self.tofu.group_id, "group_name": "두부", "is_use_first": True},
                {"group_id": self.onion.group_id, "group_name": "양파", "is_use_first": False},
            ],
        )

    def test_부족_재료는_그룹이_없으면_재료_이름으로(self):
        response = self.client.post(self.url, {}, format="json")

        cards = response.json()["recipes"]
        self.assertEqual(
            cards[1]["missing_groups"],
            [{"group_id": self.carrot.group_id, "group_name": "당근"}],
        )
        self.assertEqual(cards[4]["missing_groups"], [{"group_id": None, "group_name": "곤약"}])

    def test_요청과_노출을_저장(self):
        response = self.client.post(self.url, {"trigger": "home"}, format="json")

        saved = RecommendationRequest.objects.get(request_id=response.json()["request_id"])
        self.assertEqual(saved.user, self.user)
        self.assertEqual(saved.trigger, "home")
        self.assertEqual(saved.retrieval_version, "overlap_v1")
        self.assertEqual(len(saved.inventory_hash), 64)
        self.assertEqual(len(saved.candidates), 5)
        self.assertEqual(saved.candidates[0]["recipe_id"], self.tofu_jorim.recipe_id)
        self.assertEqual(saved.candidates[0]["overlap_score"], 1.0)

        impressions = RecommendationImpression.objects.filter(request=saved)
        self.assertEqual(impressions.count(), 5)
        first = impressions.get(recipe=self.tofu_jorim)
        self.assertEqual(first.used_items, [self.tofu.group_id])
        self.assertFalse(first.is_clicked)

    def test_묶음마다_3개까지만_보여_주고_후보는_모두_기록(self):
        make_recipe("계란국", [self.egg])
        make_recipe("계란찜", [self.egg])

        response = self.client.post(self.url, {}, format="json")

        data = response.json()
        ready = []
        for card in data["recipes"]:
            if card["section"] == "ready_now":
                ready.append(card["recipe"]["recipe_name"])
        self.assertEqual(ready, ["계란말이", "계란프라이", "계란국"])

        saved = RecommendationRequest.objects.get(request_id=data["request_id"])
        self.assertEqual(len(saved.candidates), 7)

    def test_최근_완료한_레시피는_뒤로(self):
        RecipeCompletion.objects.create(
            user=self.user, recipe=self.egg_roll, request_key=uuid.uuid4()
        )

        response = self.client.post(self.url, {}, format="json")

        ready = []
        for card in response.json()["recipes"]:
            if card["section"] == "ready_now":
                ready.append(card["recipe"]["recipe_name"])
        self.assertEqual(ready, ["계란프라이", "계란말이"])

    def test_새로_추천_받기는_오늘_보여_준_레시피를_뒤로(self):
        make_recipe("계란국", [self.egg])
        make_recipe("계란찜", [self.egg])
        self.client.post(self.url, {"trigger": "home"}, format="json")

        response = self.client.post(self.url, {"trigger": "refresh"}, format="json")

        ready = []
        for card in response.json()["recipes"]:
            if card["section"] == "ready_now":
                ready.append(card["recipe"]["recipe_name"])
        self.assertEqual(ready, ["계란찜", "계란말이", "계란프라이"])

    def test_home은_다시_불러도_같은_결과(self):
        first = self.client.post(self.url, {}, format="json").json()
        second = self.client.post(self.url, {}, format="json").json()

        first_ids = []
        for card in first["recipes"]:
            first_ids.append(card["recipe"]["recipe_id"])
        second_ids = []
        for card in second["recipes"]:
            second_ids.append(card["recipe"]["recipe_id"])
        self.assertEqual(first_ids, second_ids)

    def test_넣은_날짜가_모두_같으면_보유_기준(self):
        InventoryItem.objects.filter(user=self.user).update(purchase_date=date(2026, 12, 20))

        data = self.client.post(self.url, {}, format="json").json()

        self.assertEqual(data["basis"], "owned")
        self.assertEqual(data["use_first_groups"], [])
        sections = set()
        for card in data["recipes"]:
            sections.add(card["section"])
        self.assertEqual(sections, {"ready_now", "one_more"})

    def test_재고가_없으면_빈_추천(self):
        InventoryItem.objects.filter(user=self.user).update(status="used_up")

        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["basis"], "empty")
        self.assertEqual(data["recipes"], [])
        self.assertEqual(RecommendationRequest.objects.count(), 1)

    def test_다른_사용자의_재고는_쓰지_않음(self):
        User = get_user_model()
        other = User.objects.create_user(
            email="rec-other@example.com", password="pass1234!", nickname="다른사람"
        )
        self.client.force_authenticate(other)

        data = self.client.post(self.url, {}, format="json").json()

        self.assertEqual(data["basis"], "empty")
        self.assertEqual(data["recipes"], [])

    def test_모르는_trigger는_400(self):
        response = self.client.post(self.url, {"trigger": "query"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(RecommendationRequest.objects.count(), 0)

    def test_비회원은_401(self):
        self.client.force_authenticate(None)

        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, 401)


# 시간대 경계
class GetMealSlotTests(TestCase):
    def test_시간대_경계(self):
        cases = [
            (4, "late_night"),
            (5, "breakfast"),
            (9, "breakfast"),
            (10, "lunch"),
            (13, "lunch"),
            (14, "snack"),
            (16, "snack"),
            (17, "dinner"),
            (21, "dinner"),
            (22, "late_night"),
            (0, "late_night"),
        ]
        for hour, expected in cases:
            with self.subTest(hour=hour):
                self.assertEqual(get_meal_slot(datetime(2026, 12, 21, hour, 30)), expected)

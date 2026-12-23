"""
레시피 추천(REC-01) 테스트입니다.
세 묶음 나누기, 뒤로 미루기, 저장과 응답, 시간대, LLM 선택과 검증을 확인합니다.
"""

import uuid
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

import anthropic
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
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
from .recommendation_llm import (
    PickedRecipe,
    QueryPick,
    RecommendationPick,
    Substitute,
    make_client,
    request_picks,
    validate_picks,
)
from .recommendation_services import QUERY_DAILY_LIMIT, get_meal_slot, search_candidates
from .services import EmbeddingError


# 테스트용 재료 그룹
def make_group(name, category="채소·과일"):
    return IngredientGroup.objects.create(group_name=name, category=category)


# 테스트용 재고 한 건 (넣은 날짜 지정)
def add_stock(user, group, purchase_date):
    ingredient = Ingredient.objects.create(
        group=group,
        ingredient_name=f"{group.group_name} {user.nickname}",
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
# 키를 비워 두어 테스트가 실제 LLM을 부르지 않게 함
@override_settings(LLM_API_KEY="")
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
        response = self.client.post(self.url, {"trigger": "welcome"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(RecommendationRequest.objects.count(), 0)

    def test_비회원은_401(self):
        self.client.force_authenticate(None)

        response = self.client.post(self.url, {}, format="json")

        self.assertEqual(response.status_code, 401)


# 추천에서 상세로 들어온 경우: 추천 이유와 클릭 기록
class ImpressionTests(RecommendationTestBase):
    def setUp(self):
        super().setUp()
        self.client.post(self.url, {}, format="json")
        self.impression = RecommendationImpression.objects.get(recipe=self.tofu_jorim)

        User = get_user_model()
        self.other = User.objects.create_user(
            email="other@example.com", password="pass1234!", nickname="다른사람"
        )

    # 상세를 열고 응답의 recommendation을 돌려줌
    def get_recommendation(self, recipe, impression_id):
        url = reverse("recipe_detail", args=[recipe.recipe_id])
        response = self.client.get(url, {"impression_id": impression_id})

        self.assertEqual(response.status_code, 200)
        return response.data["recommendation"]

    def click(self, impression_id):
        return self.client.post(reverse("impression_click", args=[impression_id]))

    def test_상세에_추천_이유를_붙임(self):
        recommendation = self.get_recommendation(self.tofu_jorim, self.impression.pk)

        expected = {
            "impression_id": self.impression.pk,
            "reason": "먼저 쓸 재료를 쓸 수 있는 레시피예요.",
        }
        self.assertEqual(recommendation, expected)

    def test_상세를_열기만_해서는_클릭으로_기록하지_않음(self):
        self.get_recommendation(self.tofu_jorim, self.impression.pk)

        self.impression.refresh_from_db()
        self.assertFalse(self.impression.is_clicked)

    def test_다른_레시피나_잘못된_번호면_이유_없이_상세만(self):
        self.assertIsNone(self.get_recommendation(self.egg_fry, self.impression.pk))

        for wrong_id in ["", "abc", "-1", "0", "9" * 30]:
            with self.subTest(impression_id=wrong_id):
                self.assertIsNone(self.get_recommendation(self.tofu_jorim, wrong_id))

    def test_남의_노출과_비회원은_이유_없이_상세만(self):
        self.client.force_authenticate(self.other)
        self.assertIsNone(self.get_recommendation(self.tofu_jorim, self.impression.pk))

        self.client.force_authenticate(None)
        self.assertIsNone(self.get_recommendation(self.tofu_jorim, self.impression.pk))

    def test_클릭은_그_노출만_기록하고_다시_불러도_204(self):
        self.assertEqual(self.click(self.impression.pk).status_code, 204)
        self.assertEqual(self.click(self.impression.pk).status_code, 204)

        clicked = RecommendationImpression.objects.filter(is_clicked=True)
        self.assertEqual(clicked.get(), self.impression)

    def test_없거나_남의_노출을_클릭하면_404(self):
        self.assertEqual(self.click(999999).status_code, 404)

        self.client.force_authenticate(self.other)
        self.assertEqual(self.click(self.impression.pk).status_code, 404)

        self.impression.refresh_from_db()
        self.assertFalse(self.impression.is_clicked)

    def test_비회원이_클릭하면_401(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.click(self.impression.pk).status_code, 401)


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


# 가짜 LLM이 고른 레시피 한 건
def make_pick(recipe, section, reason="추천 이유예요.", substitutes=()):
    return PickedRecipe(
        recipe_id=recipe.recipe_id,
        section=section,
        reason=reason,
        substitutes=list(substitutes),
    )


# 가짜 request_picks 결과 (picks가 None이면 실패)
def make_log(picks=None, error=None):
    return {
        "picks": picks,
        "is_off_topic": False,
        "response": {"recipes": []},
        "error": error,
        "llm_ms": 1234,
        "input_tokens": 2000,
        "output_tokens": 500,
    }


# POST /recommendations/ 의 LLM 단계 (request_picks를 가짜로 바꿔 실제 호출 없음)
@override_settings(LLM_API_KEY="test-key")
class RecommendationLlmTests(RecommendationTestBase):
    def post(self, log):
        with patch("recipes.recommendation_services.request_picks", return_value=log) as mock:
            response = self.client.post(self.url, {"trigger": "home"}, format="json")
        self.mock = mock
        return response.json()

    def cards(self, data, section):
        rows = []
        for card in data["recipes"]:
            if card["section"] == section:
                rows.append((card["rank"], card["recipe"]["recipe_name"], card["reason"]))
        return rows

    def test_LLM이_고른_순서와_이유로_응답하고_기록을_저장(self):
        substitute = Substitute(missing="곤약", suggestion="두부로 대신할 수 있어요.")
        picks = [
            make_pick(self.tofu_soup, "use_first", "두부를 먼저 쓸 수 있어요."),
            make_pick(self.egg_fry, "ready_now", "계란 하나로 바로 돼요."),
            make_pick(self.egg_roll, "ready_now", "계란과 양파로 만들어요."),
            make_pick(self.onion_salad, "one_more", "양파로 가볍게 만들어요.", [substitute]),
        ]

        data = self.post(make_log(picks))

        self.assertEqual(data["status"], "success")
        # LLM이 덜 고른 묶음은 검색 순서로 채우고 기본 문구를 씀
        self.assertEqual(
            self.cards(data, "use_first"),
            [
                (1, "두부당근국", "두부를 먼저 쓸 수 있어요."),
                (2, "두부조림", "먼저 쓸 재료를 쓸 수 있는 레시피예요."),
            ],
        )
        self.assertEqual(
            self.cards(data, "ready_now"),
            [
                (1, "계란프라이", "계란 하나로 바로 돼요."),
                (2, "계란말이", "계란과 양파로 만들어요."),
            ],
        )
        self.assertEqual(
            data["recipes"][4]["substitutes"],
            [{"missing": "곤약", "suggestion": "두부로 대신할 수 있어요."}],
        )
        self.assertEqual(data["recipes"][0]["substitutes"], [])

        saved = RecommendationRequest.objects.get(request_id=data["request_id"])
        self.assertEqual(saved.status, "success")
        self.assertEqual(saved.llm_model, "claude-haiku-5-5")
        self.assertEqual(saved.prompt_version, "rec_v3")
        self.assertEqual(saved.llm_response, {"recipes": []})
        self.assertEqual(saved.llm_ms, 1234)
        self.assertEqual(saved.input_tokens, 2000)
        self.assertEqual(saved.output_tokens, 500)
        self.assertIsNone(saved.validation_errors)

        impression = RecommendationImpression.objects.get(request=saved, recipe=self.tofu_soup)
        self.assertEqual(impression.rank, 1)
        self.assertEqual(impression.reason, "두부를 먼저 쓸 수 있어요.")

    def test_LLM에는_이름만_넘김(self):
        self.post(make_log([]))

        llm_input = self.mock.call_args.args[0]
        self.assertEqual(llm_input["use_first"], ["두부"])
        # 후보가 있는 묶음마다 고를 개수 (전체 3개로 알아듣지 않게)
        self.assertEqual(llm_input["pick_count"], {"use_first": 2, "ready_now": 2, "one_more": 1})
        self.assertEqual(
            llm_input["sections"]["use_first"][1],
            {
                "recipe_id": self.tofu_soup.recipe_id,
                "name": "두부당근국",
                "dish_type": None,
                "used": ["두부"],
                "missing": ["당근"],
            },
        )

    def test_후보_밖_레시피와_묶음을_옮긴_항목은_제외하고_기록(self):
        picks = [
            make_pick(self.bulgogi, "ready_now"),
            make_pick(self.egg_roll, "use_first"),
            make_pick(self.egg_fry, "ready_now", "계란 하나로 바로 돼요."),
        ]

        data = self.post(make_log(picks))

        self.assertEqual(data["status"], "success")
        self.assertEqual(
            self.cards(data, "ready_now"),
            [
                (1, "계란프라이", "계란 하나로 바로 돼요."),
                (2, "계란말이", "지금 있는 재료로 바로 만들 수 있어요."),
            ],
        )
        names = []
        for card in data["recipes"]:
            names.append(card["recipe"]["recipe_name"])
        self.assertNotIn("불고기", names)

        saved = RecommendationRequest.objects.get(request_id=data["request_id"])
        self.assertEqual(
            saved.validation_errors,
            [
                {
                    "type": "unknown_recipe",
                    "recipe_id": self.bulgogi.recipe_id,
                    "section": "ready_now",
                },
                {
                    "type": "wrong_section",
                    "recipe_id": self.egg_roll.recipe_id,
                    "section": "use_first",
                },
            ],
        )

    def test_유효한_항목이_없으면_검색_결과로_대체(self):
        data = self.post(make_log([make_pick(self.bulgogi, "ready_now")]))

        self.assertEqual(data["status"], "fallback")
        self.assertEqual(
            self.cards(data, "ready_now"),
            [
                (1, "계란말이", "지금 있는 재료로 바로 만들 수 있어요."),
                (2, "계란프라이", "지금 있는 재료로 바로 만들 수 있어요."),
            ],
        )

    def test_호출이_실패하면_검색_결과로_대체하고_이유를_기록(self):
        data = self.post(make_log(None, "APITimeoutError"))

        self.assertEqual(data["status"], "fallback")
        self.assertEqual(len(data["recipes"]), 5)
        self.assertEqual(data["recipes"][0]["reason"], "먼저 쓸 재료를 쓸 수 있는 레시피예요.")

        saved = RecommendationRequest.objects.get(request_id=data["request_id"])
        self.assertEqual(
            saved.validation_errors,
            [{"type": "llm_error", "message": "APITimeoutError"}],
        )
        self.assertEqual(saved.llm_model, "claude-haiku-5-5")
        self.assertEqual(saved.llm_ms, 1234)

    def test_재고가_없으면_LLM을_부르지_않음(self):
        InventoryItem.objects.filter(user=self.user).update(status="used_up")

        data = self.post(make_log([]))

        self.assertEqual(data["basis"], "empty")
        self.mock.assert_not_called()
        saved = RecommendationRequest.objects.get(request_id=data["request_id"])
        self.assertIsNone(saved.llm_model)

    @override_settings(LLM_API_KEY="")
    def test_키가_없으면_LLM을_부르지_않음(self):
        data = self.post(make_log([]))

        self.assertEqual(data["status"], "fallback")
        self.mock.assert_not_called()


# 고른 재료로 추천 (REC-06)
class RecommendationIngredientTests(RecommendationTestBase):
    def post(self, *groups):
        body = {"trigger": "ingredient", "group_ids": [group.group_id for group in groups]}
        return self.client.post(self.url, body, format="json")

    def names(self, response):
        return [card["recipe"]["recipe_name"] for card in response.json()["recipes"]]

    def test_고른_재료가_들어가는_레시피만_부족한_재료가_적은_순서로(self):
        response = self.post(self.onion)
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["basis"], "ingredient")
        self.assertEqual(
            data["picked_groups"], [{"group_id": self.onion.group_id, "group_name": "양파"}]
        )
        # 두부조림·계란말이는 부족 0개(먼저 쓸 두부가 앞), 샐러드 1개, 불고기 2개
        self.assertEqual(self.names(response), ["두부조림", "계란말이", "양파샐러드", "불고기"])
        self.assertEqual({card["section"] for card in data["recipes"]}, {"ingredient"})
        last = data["recipes"][-1]
        self.assertEqual((last["owned_cnt"], last["total_cnt"]), (1, 3))
        self.assertEqual(len(last["missing_groups"]), 2)

    def test_여러_재료를_고르면_많이_쓰는_레시피부터(self):
        response = self.post(self.onion, self.beef, self.carrot, self.onion)
        rows = [
            (card["recipe"]["recipe_name"], card["picked_names"])
            for card in response.json()["recipes"]
        ]
        # 불고기는 부족 재료가 더 많지만 고른 재료를 모두 써서 맨 앞
        self.assertEqual(rows[0], ("불고기", ["양파", "소고기", "당근"]))
        self.assertEqual(rows[1], ("두부조림", ["양파"]))
        self.assertEqual(len(response.json()["picked_groups"]), 3)

        # 고른 순서가 달라도 같은 재료면 이미 보여 준 레시피는 뒤로
        make_recipe("당근볶음밥", [self.carrot, self.beef, self.egg])
        again = self.names(self.post(self.carrot, self.onion, self.beef))
        self.assertEqual(again[0], "당근볶음밥")

    def test_자동_추천에는_고른_재료가_없음(self):
        response = self.client.post(self.url, {"trigger": "home"}, format="json")
        self.assertEqual(response.json()["picked_groups"], [])
        self.assertEqual(response.json()["recipes"][0]["picked_names"], [])

    def test_양념과_쓰는_레시피가_없는_재료(self):
        self.assertEqual(self.names(self.post(self.soy)), ["두부조림"])
        self.assertEqual(self.names(self.post(make_group("무화과"))), [])

    def test_6개까지_보여_주고_다시_고르면_안_본_레시피부터(self):
        for number in range(7):
            make_recipe(f"계란요리{number}", [self.egg])
        first = self.names(self.post(self.egg))
        # 다른 재료로 보여 준 것은 영향을 주지 않음
        self.post(self.onion)
        second = self.names(self.post(self.egg))
        self.assertEqual((len(first), len(second)), (6, 6))
        self.assertEqual(len(set(first) & set(second)), 3)  # 계란 레시피는 모두 9개

    def test_재료가_없거나_모르는_재료면_400(self):
        for ids in (None, [], [999999], [self.egg.group_id] * 11):
            body = {} if ids is None else {"group_ids": ids}
            with self.subTest(body=body):
                response = self.client.post(
                    self.url, {"trigger": "ingredient", **body}, format="json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("group_ids", response.json()["error"]["fields"])

    @override_settings(LLM_API_KEY="test-key")
    def test_LLM이_고른_순서로_보여_주고_나머지는_검색_순서로_채움(self):
        log = make_log(
            [
                make_pick(self.bulgogi, "ingredient", "양파를 넣은 불고기예요."),
                make_pick(self.egg_fry, "ingredient"),  # 양파가 없는 레시피라 제외
            ]
        )
        with patch("recipes.recommendation_services.request_picks", return_value=log) as mock:
            response = self.post(self.onion)

        self.assertEqual(self.names(response), ["불고기", "두부조림", "계란말이", "양파샐러드"])
        self.assertEqual(response.json()["recipes"][0]["reason"], "양파를 넣은 불고기예요.")
        self.assertEqual(mock.call_args.args[0]["picked"], ["양파"])
        saved = RecommendationRequest.objects.get()
        self.assertEqual(saved.trigger, "ingredient")
        self.assertEqual(saved.prompt_version, "rec_ingredient_v1")
        self.assertEqual(saved.retrieval_version, "ingredient_v1")


# 한 문장 요청 (임베딩과 LLM을 가짜로 바꿔 실제 호출 없음)
@override_settings(LLM_API_KEY="test-key")
class RecommendationQueryTests(RecommendationTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # 요청 문장과 방향이 같은 레시피(유사도 1)는 부족 재료가 2개인 불고기뿐
        cls.query_vector = [1.0] + [0.0] * 1535
        cls.other_vector = [0.0, 1.0] + [0.0] * 1534
        Recipe.objects.update(embedding=cls.other_vector)
        cls.bulgogi.embedding = cls.query_vector
        cls.bulgogi.save()

    # vector가 None이면 임베딩 실패
    def post(self, log, query="고기 요리", vector="default"):
        if vector == "default":
            vector = self.query_vector
        error = None
        if vector is None:
            error = EmbeddingError("실패")

        path = "recipes.recommendation_services"
        with (
            patch(f"{path}.embed_text", return_value=vector, side_effect=error) as embed,
            patch(f"{path}.request_picks", return_value=log) as llm,
        ):
            response = self.client.post(
                self.url, {"trigger": "query", "query": query}, format="json"
            )
        self.embed = embed
        self.llm = llm
        return response

    def names(self, response):
        names = []
        for card in response.json()["recipes"]:
            names.append(card["recipe"]["recipe_name"])
        return names

    def test_부족_재료가_2개여도_요청에_맞으면_추천(self):
        log = make_log([make_pick(self.bulgogi, "query", "고기 요리라 잘 맞아요.")])

        response = self.post(log, query="  고기 요리  ")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["basis"], "query")
        self.assertEqual(data["query"], "고기 요리")
        # LLM이 고른 1개만 (검색 순서로 채우지 않음)
        self.assertEqual(self.names(response), ["불고기"])
        card = data["recipes"][0]
        self.assertEqual(card["section"], "query")
        self.assertEqual(len(card["missing_groups"]), 2)

        saved = RecommendationRequest.objects.get(request_id=data["request_id"])
        self.assertEqual(saved.query_text, "고기 요리")
        self.assertEqual(saved.retrieval_version, "hybrid_v1")
        self.assertEqual(saved.prompt_version, "rec_query_v1")
        self.assertEqual(saved.candidates[0]["recipe_id"], self.bulgogi.recipe_id)
        self.assertEqual(saved.candidates[0]["similarity"], 1.0)
        self.assertEqual(saved.candidates[0]["score"], 1.033)

    def test_요청_문장은_데이터로만_넘김(self):
        self.post(make_log([]))

        llm_input = self.llm.call_args.args[0]
        self.assertEqual(llm_input["request"], "고기 요리")
        self.assertEqual(list(llm_input["sections"]), ["query"])
        self.assertNotIn("pick_count", llm_input)

    def test_요리와_관계없으면_off_topic이고_노출_없음(self):
        log = make_log([])
        log["is_off_topic"] = True

        response = self.post(log, query="오늘 날씨 어때")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "off_topic")
        self.assertEqual(response.json()["recipes"], [])
        self.assertEqual(RecommendationImpression.objects.count(), 0)
        self.assertEqual(RecommendationRequest.objects.get().status, "off_topic")

    def test_LLM이_실패하면_요청과_비슷한_순서로_6개(self):
        log = make_log(None)
        log["error"] = "APITimeoutError"

        response = self.post(log)

        self.assertEqual(response.json()["status"], "fallback")
        names = self.names(response)
        self.assertEqual(names[0], "불고기")
        self.assertEqual(len(names), 6)
        self.assertEqual(response.json()["recipes"][0]["reason"], "요청과 비슷한 레시피예요.")

    def test_재고가_없어도_요청_문장으로_추천(self):
        InventoryItem.objects.filter(user=self.user).update(status="used_up")
        log = make_log([make_pick(self.bulgogi, "query", "고기 요리라 잘 맞아요.")])

        response = self.post(log)

        self.assertEqual(response.json()["basis"], "query")
        self.assertEqual(self.names(response), ["불고기"])
        self.assertEqual(response.json()["recipes"][0]["owned_cnt"], 0)

    def test_임베딩이_실패하면_재료_겹침_후보에서_LLM이_고름(self):
        log = make_log([make_pick(self.egg_fry, "query", "계란 요리예요.")])

        response = self.post(log, vector=None)

        self.assertEqual(response.json()["status"], "success")
        self.assertEqual(self.names(response), ["계란프라이"])
        saved = RecommendationRequest.objects.get()
        self.assertEqual(saved.validation_errors, [{"type": "embedding_error"}])

    def test_임베딩과_LLM이_모두_실패하면_502(self):
        log = make_log(None)
        log["error"] = "APITimeoutError"

        response = self.post(log, vector=None)

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["code"], "external_api_error")
        self.assertEqual(RecommendationRequest.objects.count(), 0)

    def test_임베딩이_실패하고_재고도_없으면_LLM을_부르지_않고_502(self):
        InventoryItem.objects.filter(user=self.user).update(status="used_up")

        response = self.post(make_log([]), vector=None)

        self.assertEqual(response.status_code, 502)
        self.llm.assert_not_called()

    def test_같은_문장을_다시_요청하면_보여_준_레시피는_뒤로(self):
        log = make_log([make_pick(self.bulgogi, "query", "고기 요리라 잘 맞아요.")])
        self.post(log)

        self.post(log)
        candidates = RecommendationRequest.objects.first().candidates
        self.assertEqual(candidates[-1]["recipe_id"], self.bulgogi.recipe_id)

        # 다른 문장이면 뒤로 미루지 않음
        self.post(log, query="구워 먹는 요리")
        candidates = RecommendationRequest.objects.first().candidates
        self.assertEqual(candidates[0]["recipe_id"], self.bulgogi.recipe_id)

    def test_문장이_없거나_비었거나_100자를_넘으면_400(self):
        bodies = [
            {"trigger": "query"},
            {"trigger": "query", "query": "   "},
            {"trigger": "query", "query": "가" * 101},
        ]
        for body in bodies:
            response = self.client.post(self.url, body, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertIn("query", response.json()["error"]["fields"])

        self.assertEqual(self.post(make_log([]), query="가" * 100).status_code, 200)

    def test_하루_30회를_넘으면_429이고_자동_추천은_계속_됨(self):
        for _ in range(QUERY_DAILY_LIMIT - 1):
            RecommendationRequest.objects.create(
                user=self.user,
                trigger="query",
                query_text="고기 요리",
                input_snapshot={},
                inventory_hash="",
                retrieval_version="hybrid_v1",
                status="success",
            )
        self.assertEqual(self.post(make_log([])).status_code, 200)

        response = self.post(make_log([]))

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["message"], "오늘 요청 추천을 모두 사용했어요")
        self.embed.assert_not_called()
        self.llm.assert_not_called()

        # 자동 추천은 횟수와 상관없음
        with patch("recipes.recommendation_services.request_picks", return_value=make_log([])):
            response = self.client.post(self.url, {"trigger": "home"}, format="json")
        self.assertEqual(response.status_code, 200)

        # 어제 기록은 세지 않음
        yesterday = timezone.now() - timedelta(days=1)
        first = RecommendationRequest.objects.filter(trigger="query").last()
        RecommendationRequest.objects.filter(pk=first.pk).update(created_at=yesterday)
        self.assertEqual(self.post(make_log([])).status_code, 200)

    @override_settings(LLM_API_KEY="")
    def test_자동_추천은_요청_문장을_쓰지_않음(self):
        response = self.client.post(
            self.url, {"trigger": "home", "query": "고기 요리"}, format="json"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["query"])


# LLM 호출 1회 (make_client를 가짜로 바꿔 실제 호출 없음)
class RequestPicksTests(SimpleTestCase):
    def call(self, response=None, error=None, llm_input=None):
        client = Mock()
        if error is not None:
            client.messages.parse.side_effect = error
        else:
            client.messages.parse.return_value = response
        with patch("recipes.recommendation_llm.make_client", return_value=client):
            result = request_picks(llm_input or {"sections": {}})
        self.kwargs = client.messages.parse.call_args.kwargs
        return result

    def make_response(self, stop_reason="end_turn"):
        pick = PickedRecipe(recipe_id=1, section="ready_now", reason="이유예요.", substitutes=[])
        return SimpleNamespace(
            stop_reason=stop_reason,
            parsed_output=RecommendationPick(recipes=[pick]),
            usage=SimpleNamespace(input_tokens=2000, output_tokens=500),
        )

    def test_정상_응답(self):
        result = self.call(self.make_response())

        self.assertEqual(result["picks"][0].recipe_id, 1)
        self.assertEqual(result["response"]["recipes"][0]["section"], "ready_now")
        self.assertIsNone(result["error"])
        self.assertEqual(result["input_tokens"], 2000)
        self.assertEqual(result["output_tokens"], 500)
        self.assertIsNotNone(result["llm_ms"])
        self.assertEqual(self.kwargs["thinking"], {"type": "disabled"})

    def test_요청_문장이_있으면_요청용_프롬프트를_쓰고_관계없는_요청을_알림(self):
        response = self.make_response()
        response.parsed_output = QueryPick(is_food_request=False, recipes=[])

        result = self.call(response, llm_input={"sections": {}, "request": "안녕"})

        self.assertTrue(result["is_off_topic"])
        self.assertIs(self.kwargs["output_format"], QueryPick)
        # 요청 문장은 시스템 프롬프트가 아니라 입력 JSON에만 있음
        self.assertNotIn("안녕", self.kwargs["system"])
        self.assertIn("안녕", self.kwargs["messages"][0]["content"])

    def test_시간_초과(self):
        result = self.call(error=anthropic.APITimeoutError(request=None))

        self.assertIsNone(result["picks"])
        self.assertEqual(result["error"], "APITimeoutError")
        self.assertIsNotNone(result["llm_ms"])

    def test_호출_실패(self):
        result = self.call(error=anthropic.APIConnectionError(request=None))

        self.assertIsNone(result["picks"])
        self.assertEqual(result["error"], "APIConnectionError")

    def test_응답이_끊기면_실패(self):
        result = self.call(self.make_response("max_tokens"))

        self.assertIsNone(result["picks"])
        self.assertEqual(result["error"], "stop_reason: max_tokens")
        self.assertEqual(result["output_tokens"], 500)

    def test_시간_제한은_합쳐서_15초이고_재시도_없음(self):
        with override_settings(LLM_API_KEY="test-key"):
            client = make_client()

        self.assertEqual(client.max_retries, 0)
        self.assertEqual(client.timeout.connect + client.timeout.read, 15)


# LLM이 고른 항목 검증
class ValidatePicksTests(SimpleTestCase):
    llm_input = {
        "sections": {
            "ready_now": [
                {"recipe_id": 1, "missing": []},
                {"recipe_id": 2, "missing": []},
                {"recipe_id": 3, "missing": []},
                {"recipe_id": 4, "missing": []},
            ],
            "one_more": [
                {"recipe_id": 5, "missing": ["마늘"]},
            ],
        }
    }

    def pick(self, recipe_id, section, substitutes=()):
        return PickedRecipe(
            recipe_id=recipe_id,
            section=section,
            reason=" 이유예요. ",
            substitutes=list(substitutes),
        )

    def test_중복과_개수_초과는_제외(self):
        picks = [
            self.pick(1, "ready_now"),
            self.pick(1, "ready_now"),
            self.pick(2, "ready_now"),
            self.pick(3, "ready_now"),
            self.pick(4, "ready_now"),
        ]

        valid, errors = validate_picks(picks, self.llm_input, 3)

        ids = []
        for item in valid["ready_now"]:
            ids.append(item["recipe_id"])
        self.assertEqual(ids, [1, 2, 3])
        self.assertEqual(valid["ready_now"][0]["reason"], "이유예요.")
        self.assertEqual(valid["one_more"], [])
        self.assertEqual(
            errors,
            [
                {"type": "duplicate", "recipe_id": 1, "section": "ready_now"},
                {"type": "over_limit", "recipe_id": 4, "section": "ready_now"},
            ],
        )

    def test_없는_묶음_이름은_묶음_옮김으로_처리(self):
        valid, errors = validate_picks([self.pick(1, "best")], self.llm_input, 3)

        self.assertEqual(valid["ready_now"], [])
        self.assertEqual(errors, [{"type": "wrong_section", "recipe_id": 1, "section": "best"}])

    def test_부족_재료에_없는_대체_제안은_버림(self):
        substitutes = [
            Substitute(missing="마늘", suggestion="생강으로 대신할 수 있어요."),
            Substitute(missing="양파", suggestion="대파로 대신할 수 있어요."),
        ]

        valid, errors = validate_picks([self.pick(5, "one_more", substitutes)], self.llm_input, 3)

        self.assertEqual(
            valid["one_more"][0]["substitutes"],
            [{"missing": "마늘", "suggestion": "생강으로 대신할 수 있어요."}],
        )
        self.assertEqual(errors, [])

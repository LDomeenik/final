"""
요리 완료(REC-05) 테스트입니다.
완료 확인 화면 데이터, 완료 처리(재고 차감·점수·중복 요청), 이번 주 요리한 날을 확인합니다.
"""

import uuid
from datetime import date

import time_machine
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from ingredients.models import SEASONING_CATEGORY, Ingredient, IngredientGroup
from inventory.models import InventoryEvent, InventoryItem
from inventory.services import create_inventory_items
from scores.models import ScoreEvent

from .completion_services import count_cooked_days
from .models import (
    Recipe,
    RecipeCompletion,
    RecipeIngredient,
    RecommendationImpression,
    RecommendationRequest,
)


# 테스트용 표준 재료 (그룹도 같이 만듦)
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


# 요리 완료 공통 준비: 두부조림 (두부·양파·대파·간장, 양파는 양념장에도 한 번 더)
class CompletionTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="cook@example.com", password="pass1234!", nickname="요리사"
        )
        cls.other = User.objects.create_user(
            email="cook-other@example.com", password="pass1234!", nickname="다른사람"
        )
        cls.tofu = make_ingredient("두부", "가공식품")
        cls.onion = make_ingredient("양파")
        cls.leek = make_ingredient("대파")
        cls.soy = make_ingredient("간장", SEASONING_CATEGORY)
        cls.carrot = make_ingredient("당근")  # 레시피에 없는 재료 ("재료 추가")

        cls.recipe = Recipe.objects.create(
            source=Recipe.Source.PUBLIC, recipe_name="두부조림", is_recommendable=False
        )
        for order, (ingredient, amount) in enumerate(
            [
                (cls.tofu, "1모"),
                (cls.onion, "1/2개"),
                (cls.leek, "1대"),
                (cls.soy, "2큰술"),
                (cls.onion, "약간"),
            ]
        ):
            RecipeIngredient.objects.create(
                recipe=cls.recipe,
                group=ingredient.group,
                raw_text=f"{ingredient.ingredient_name} {amount}",
                ingredient_name=ingredient.ingredient_name,
                amount_text=amount,
                match_source=RecipeIngredient.MatchSource.MANUAL,
                sort_order=order,
            )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def make_item(self, ingredient, purchase_date, user=None, registered="2026-12-15 12:00"):
        # 재고 1건 (등록 시각을 따로 정해야 "등록 다음 날부터" 점수 조건을 맞출 수 있음)
        with time_machine.travel(f"{registered} +0900", tick=False):
            [item] = create_inventory_items(
                user or self.user, [{"ingredient": ingredient, "purchase_date": purchase_date}]
            )
        return item


# 완료 확인 화면 데이터 (GET /api/v1/recipes/{id}/completion-preview/)
class CompletionPreviewAPITests(CompletionTestBase):
    def url(self, recipe_id=None):
        return reverse("completion_preview", args=[recipe_id or self.recipe.pk])

    def test_레시피_재료_중_내_재료_그룹만_한_줄씩(self):
        self.make_item(self.tofu, date(2026, 12, 10))
        self.make_item(self.tofu, date(2026, 12, 14))
        self.make_item(self.onion, date(2026, 12, 12))
        self.make_item(self.soy, date(2026, 12, 1))
        self.make_item(self.carrot, date(2026, 12, 1))  # 레시피에 없음

        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 200)
        rows = response.json()["ingredients"]
        self.assertEqual([row["group_name"] for row in rows], ["두부", "양파", "간장"])
        tofu, onion, soy = rows
        self.assertEqual((tofu["lot_cnt"], tofu["oldest_purchase_date"]), (2, "2026-12-10"))
        self.assertEqual(onion["amount_text"], "1/2개")  # 양파는 첫 재료 줄만
        self.assertFalse(tofu["is_seasoning"])
        self.assertTrue(soy["is_seasoning"])

    # 얼린 건이 더 오래됐어도 먼저 처리될 얼리지 않은 건의 날짜, 모두 얼렸으면 얼린 건의 날짜
    def test_date_of_lot_to_use(self):
        frozen = self.make_item(self.tofu, date(2026, 12, 1))
        fresh = self.make_item(self.tofu, date(2026, 12, 14))
        InventoryItem.objects.filter(pk=frozen.pk).update(is_frozen=True)
        [row] = self.client.get(self.url()).json()["ingredients"]
        self.assertEqual((row["lot_cnt"], row["oldest_purchase_date"]), (2, "2026-12-14"))

        InventoryItem.objects.filter(pk=fresh.pk).update(is_frozen=True)
        [row] = self.client.get(self.url()).json()["ingredients"]
        self.assertEqual(row["oldest_purchase_date"], "2026-12-01")

    def test_다_쓴_재고는_빠짐(self):
        item = self.make_item(self.tofu, date(2026, 12, 10))
        item.status = InventoryItem.Status.USED_UP
        item.save(update_fields=["status"])

        response = self.client.get(self.url())

        self.assertEqual(response.json()["ingredients"], [])

    def test_삭제된_레시피면_404(self):
        Recipe.objects.filter(pk=self.recipe.pk).update(is_active=False)

        response = self.client.get(self.url())

        self.assertEqual(response.status_code, 404)

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)

        self.assertEqual(self.client.get(self.url()).status_code, 401)


# 요리 완료 (POST /api/v1/recipe-completions/)
@time_machine.travel("2026-12-21 19:00 +0900", tick=False)
class RecipeCompletionAPITests(CompletionTestBase):
    url = reverse("recipe_completion_create")

    def complete(self, group_ids, key=None, **extra):
        body = {
            "request_key": str(key or uuid.uuid4()),
            "recipe_id": self.recipe.pk,
            "used_up_group_ids": group_ids,
            **extra,
        }
        return self.client.post(self.url, body, format="json")

    def test_그룹마다_가장_오래된_건만_다_쓰고_점수(self):
        # 두부(12/05)가 가장 오래돼 먼저 쓸 재료, 양파(12/12)는 아님
        tofu_old = self.make_item(self.tofu, date(2026, 12, 5))
        tofu_new = self.make_item(self.tofu, date(2026, 12, 14))
        onion = self.make_item(self.onion, date(2026, 12, 12))
        self.make_item(self.leek, date(2026, 12, 13))

        response = self.complete([self.tofu.group_id, self.onion.group_id])

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["use_first_used_cnt"], 1)
        self.assertEqual(data["message"], "먼저 쓸 재료 1개 소진")
        self.assertEqual([row["item_id"] for row in data["consumed"]], [tofu_old.pk, onion.pk])
        self.assertEqual(data["consumed"][0]["remaining_lot_cnt"], 1)  # 두부 1건 더 있음
        self.assertEqual(data["score"]["delta"], 5)  # 선입재고 +3, 다 씀 +2
        self.assertEqual(data["score"]["current_score"], 55)
        self.assertEqual(data["challenge"], {"cooked_days": 1, "target_days": 4})
        self.assertEqual(data["badges_earned"], [])

        tofu_old.refresh_from_db()
        tofu_new.refresh_from_db()
        self.assertEqual(tofu_old.status, InventoryItem.Status.USED_UP)
        self.assertEqual(tofu_new.status, InventoryItem.Status.ACTIVE)
        completion = RecipeCompletion.objects.get()
        event = tofu_old.events.last()
        self.assertEqual(event.event_type, InventoryEvent.EventType.CONSUMED)
        self.assertEqual(event.completion, completion)

    def test_레시피에_없는_재료도_다_쓴_재료로_체크(self):
        carrot = self.make_item(self.carrot, date(2026, 12, 10))

        response = self.complete([self.carrot.group_id])

        self.assertEqual(response.status_code, 201)
        carrot.refresh_from_db()
        self.assertEqual(carrot.status, InventoryItem.Status.USED_UP)

    def test_같은_요청_키면_처음_결과를_200으로(self):
        self.make_item(self.tofu, date(2026, 12, 5))
        self.make_item(self.tofu, date(2026, 12, 14))
        key = uuid.uuid4()

        first = self.complete([self.tofu.group_id], key=key)
        second = self.complete([self.tofu.group_id], key=key)

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["completion_id"], first.json()["completion_id"])
        self.assertEqual(second.json()["score"]["delta"], first.json()["score"]["delta"])
        self.assertEqual(RecipeCompletion.objects.count(), 1)
        # 두 번째 요청이 두부를 한 번 더 차감하지 않음
        self.assertEqual(
            InventoryItem.objects.filter(status=InventoryItem.Status.ACTIVE).count(), 1
        )

    def test_남의_요청_키면_409(self):
        key = uuid.uuid4()
        RecipeCompletion.objects.create(user=self.other, recipe=self.recipe, request_key=key)

        response = self.complete([], key=key, confirm_without_inventory=True)

        self.assertEqual(response.status_code, 409)

    def test_재료_없이는_확인해야_완료(self):
        self.assertEqual(self.complete([]).status_code, 400)

        response = self.complete([], confirm_without_inventory=True)

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["consumed"], [])
        self.assertEqual(data["score"]["delta"], 0)
        self.assertEqual(data["message"], "요리 완료")

    def test_양념은_체크할_수_없고_아무것도_저장하지_않음(self):
        self.make_item(self.soy, date(2026, 12, 5))
        tofu = self.make_item(self.tofu, date(2026, 12, 5))

        response = self.complete([self.tofu.group_id, self.soy.group_id])

        self.assertEqual(response.status_code, 400)
        self.assertFalse(RecipeCompletion.objects.exists())  # 완료 기록도 되돌림
        tofu.refresh_from_db()
        self.assertEqual(tofu.status, InventoryItem.Status.ACTIVE)

    def test_한_번도_없던_재료면_404(self):
        response = self.complete([self.leek.group_id])

        self.assertEqual(response.status_code, 404)
        self.assertFalse(RecipeCompletion.objects.exists())

    def test_이미_다_쓴_재료면_409(self):
        item = self.make_item(self.tofu, date(2026, 12, 5))
        item.status = InventoryItem.Status.USED_UP
        item.save(update_fields=["status"])

        response = self.complete([self.tofu.group_id])

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json()["error"]["message"], "재고가 바뀌었어요. 다시 확인해 주세요."
        )

    def test_오늘_넣은_재료는_점수_없음(self):
        self.make_item(self.tofu, date(2026, 12, 21), registered="2026-12-21 09:00")

        response = self.complete([self.tofu.group_id])

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["score"]["delta"], 0)
        self.assertFalse(ScoreEvent.objects.exists())

    def test_다른_사람의_재고는_차감하지_않음(self):
        others = self.make_item(self.tofu, date(2026, 12, 5), user=self.other)

        response = self.complete([self.tofu.group_id])

        self.assertEqual(response.status_code, 404)
        others.refresh_from_db()
        self.assertEqual(others.status, InventoryItem.Status.ACTIVE)

    def test_중복_그룹이나_삭제된_레시피는_400(self):
        self.assertEqual(self.complete([self.tofu.group_id, self.tofu.group_id]).status_code, 400)

        Recipe.objects.filter(pk=self.recipe.pk).update(is_active=False)
        response = self.complete([], confirm_without_inventory=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn("recipe_id", response.json()["error"]["fields"])


# 이번 주 요리한 날 (하루 여러 번 요리해도 1일, 월요일 시작)
class CountCookedDaysTests(CompletionTestBase):
    def complete_at(self, when):
        with time_machine.travel(f"{when} +0900", tick=False):
            RecipeCompletion.objects.create(
                user=self.user, recipe=self.recipe, request_key=uuid.uuid4()
            )

    def test_같은_날_두_번이면_1일(self):
        self.complete_at("2026-12-21 08:00")
        self.complete_at("2026-12-21 19:00")

        self.assertEqual(count_cooked_days(self.user, date(2026, 12, 21)), 1)

    def test_이번_주_날짜_수만(self):
        self.complete_at("2026-12-20 20:00")  # 지난주 일요일
        self.complete_at("2026-12-21 08:00")  # 월
        self.complete_at("2026-12-23 08:00")  # 수
        self.complete_at("2026-12-23 23:30")  # 수 (한국 시간 밤, UTC로는 같은 날 14:30)

        self.assertEqual(count_cooked_days(self.user, date(2026, 12, 23)), 2)

    def test_자정_직후는_그날로(self):
        self.complete_at("2026-12-22 00:10")  # 한국 화요일 0시 10분 (UTC로는 월요일)

        self.assertEqual(count_cooked_days(self.user, date(2026, 12, 22)), 1)


# 추천에서 들어온 요리 완료 (impression_id, REC-01)
class CompletionImpressionTests(CompletionTestBase):
    def make_impression(self, user, recipe):
        recommendation = RecommendationRequest.objects.create(
            user=user,
            trigger=RecommendationRequest.Trigger.HOME,
            input_snapshot={},
            inventory_hash="test",
            retrieval_version="test",
            status=RecommendationRequest.Status.FALLBACK,
        )
        return RecommendationImpression.objects.create(
            request=recommendation, user=user, recipe=recipe, rank=1
        )

    # 재료 처리 없이 완료하고, 저장된 완료 기록을 돌려줌
    def complete(self, impression_id):
        body = {
            "request_key": str(uuid.uuid4()),
            "recipe_id": self.recipe.pk,
            "confirm_without_inventory": True,
            "impression_id": impression_id,
        }
        response = self.client.post(reverse("recipe_completion_create"), body, format="json")

        self.assertEqual(response.status_code, 201)
        return RecipeCompletion.objects.get(pk=response.json()["completion_id"])

    # 완료 확인 화면이 돌려주는 노출 번호
    def preview(self, impression_id):
        url = reverse("completion_preview", args=[self.recipe.pk])
        response = self.client.get(url, {"impression_id": impression_id})

        self.assertEqual(response.status_code, 200)
        return response.json()["impression_id"]

    def test_내_추천이면_완료_기록에_연결(self):
        impression = self.make_impression(self.user, self.recipe)

        self.assertEqual(self.preview(impression.pk), impression.pk)
        self.assertEqual(self.complete(impression.pk).impression, impression)

    def test_맞지_않는_추천이면_연결_없이_완료(self):
        other_recipe = Recipe.objects.create(
            source=Recipe.Source.PUBLIC, recipe_name="계란찜", is_recommendable=False
        )
        others = self.make_impression(self.other, self.recipe)
        wrong_recipe = self.make_impression(self.user, other_recipe)

        for impression_id in [others.pk, wrong_recipe.pk, 999999]:
            with self.subTest(impression_id=impression_id):
                self.assertIsNone(self.preview(impression_id))
                self.assertIsNone(self.complete(impression_id).impression)

        self.assertIsNone(self.complete(None).impression)

    def test_숫자가_아닌_번호여도_완료_확인_화면은_열림(self):
        self.assertIsNone(self.preview("abc"))

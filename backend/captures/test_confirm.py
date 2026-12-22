"""
캡처 확정(INV-02) 서비스 테스트입니다. (confirm_capture, record_alias)
LLM은 부르지 않고, 인식이 끝난 캡처를 직접 만들어 확인합니다.
"""

from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.exceptions import ValidationError

from common.exceptions import ConflictError
from ingredients.models import ProductAlias
from inventory.models import InventoryEvent, InventoryItem

from .models import Capture, CaptureItem
from .services import confirm_capture, record_alias
from .tests import make_ingredient

ORDER_DATE = date(2026, 12, 18)


# 인식이 끝난 캡처: 양파(예측 성공) · 애호박(예측 실패) · 키친타월(식재료 아님)
class ConfirmTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="confirm@example.com", password="pass1234!", nickname="확정"
        )
        cls.onion = make_ingredient("양파")
        cls.zucchini = make_ingredient("애호박")
        cls.capture = Capture.objects.create(
            user=cls.user,
            image_path="captures/test.png",
            image_hash="a" * 64,
            status=Capture.Status.RECOGNIZED,
        )
        cls.onion_line = CaptureItem.objects.create(
            capture=cls.capture,
            raw_product_name="국내산 양파, 300g, 3개",
            predicted_ingredient=cls.onion,
        )
        cls.zucchini_line = CaptureItem.objects.create(
            capture=cls.capture, raw_product_name="인큐 호박, 1개"
        )
        cls.towel_line = CaptureItem.objects.create(
            capture=cls.capture, raw_product_name="키친타월 6롤", predicted_is_food=False
        )

    # 확인 화면에서 보낸 값 (serializer 검증이 끝난 모양)
    def rows(self):
        return [
            {
                "capture_item_id": self.onion_line.pk,
                "is_excluded": False,
                "ingredient": self.onion,
            },
            {
                "capture_item_id": self.zucchini_line.pk,
                "is_excluded": False,
                "ingredient": self.zucchini,
            },
            {"capture_item_id": self.towel_line.pk, "is_excluded": True},
        ]

    # 아무것도 저장되지 않았는지 확인
    def assert_nothing_saved(self):
        self.capture.refresh_from_db()
        self.onion_line.refresh_from_db()
        self.assertEqual(self.capture.status, Capture.Status.RECOGNIZED)
        self.assertIsNone(self.onion_line.confirmed_ingredient)
        self.assertEqual(InventoryItem.objects.count(), 0)
        self.assertEqual(InventoryEvent.objects.count(), 0)
        self.assertEqual(ProductAlias.objects.count(), 0)


# 확정 (confirm_capture)
class ConfirmCaptureTests(ConfirmTestBase):
    # 1. 제외하지 않은 품목만 재고가 되고, 넣은 날짜는 구매일
    def test_creates_inventory_from_included_items(self):
        created = confirm_capture(self.capture, ORDER_DATE, self.rows())

        self.assertEqual([item.ingredient for item in created], [self.onion, self.zucchini])
        self.assertEqual({item.purchase_date for item in created}, {ORDER_DATE})
        self.assertEqual(
            [item.capture_item for item in created], [self.onion_line, self.zucchini_line]
        )
        self.assertEqual(InventoryEvent.objects.filter(event_type="created").count(), 2)

    # 2. 캡처와 품목에 확정값이 남음 (예측값은 평가용으로 그대로)
    def test_saves_confirmed_values(self):
        confirm_capture(self.capture, ORDER_DATE, self.rows())

        self.capture.refresh_from_db()
        self.assertEqual(self.capture.status, Capture.Status.CONFIRMED)
        self.assertEqual(self.capture.purchase_date, ORDER_DATE)
        self.assertIsNotNone(self.capture.confirmed_at)

        self.zucchini_line.refresh_from_db()
        self.assertEqual(self.zucchini_line.confirmed_ingredient, self.zucchini)
        self.assertIsNone(self.zucchini_line.predicted_ingredient)

        self.towel_line.refresh_from_db()
        self.assertTrue(self.towel_line.is_excluded)
        self.assertIsNone(self.towel_line.confirmed_ingredient)

    # 3. 별칭은 다듬은 상품명으로, 제외한 품목은 남기지 않음
    def test_records_aliases_for_included_items(self):
        confirm_capture(self.capture, ORDER_DATE, self.rows())

        aliases = {a.alias_text: a.ingredient for a in ProductAlias.objects.all()}
        self.assertEqual(aliases, {"국내산 양파, 300g": self.onion, "인큐 호박": self.zucchini})

    # 4. 두 번 저장: 두 번째는 409, 재고는 한 번만
    #    stale은 첫 저장 전에 읽어 둔 객체라 status가 아직 recognized (버튼을 두 번 누른 상황)
    def test_second_confirm_conflicts(self):
        stale = Capture.objects.get(pk=self.capture.pk)
        confirm_capture(self.capture, ORDER_DATE, self.rows())

        with self.assertRaises(ConflictError):
            confirm_capture(stale, ORDER_DATE, self.rows())
        self.assertEqual(InventoryItem.objects.count(), 2)

    # 5. 인식에 실패한 캡처는 확정할 수 없음
    def test_failed_capture_conflicts(self):
        Capture.objects.filter(pk=self.capture.pk).update(status=Capture.Status.FAILED)

        with self.assertRaises(ConflictError):
            confirm_capture(self.capture, ORDER_DATE, self.rows())

    # 6. 품목이 빠짐 / 두 번 들어감 / 다른 캡처의 품목 → 400
    def test_items_must_match_capture(self):
        other_capture = Capture.objects.create(
            user=self.user, image_hash="b" * 64, status=Capture.Status.RECOGNIZED
        )
        other_line = CaptureItem.objects.create(capture=other_capture, raw_product_name="두부")
        rows = self.rows()
        cases = {
            "빠짐": rows[:2],
            "두 번": [*rows, rows[0]],
            "다른 캡처": [*rows, {"capture_item_id": other_line.pk, "is_excluded": True}],
        }

        for name, case in cases.items():
            with self.subTest(name), self.assertRaises(ValidationError):
                confirm_capture(self.capture, ORDER_DATE, case)
        self.assert_nothing_saved()

    # 7. 중간에 실패하면 모두 원래대로 (별칭 저장에서 에러가 난 상황)
    def test_rolls_back_everything_on_error(self):
        with (
            mock.patch("captures.services.record_alias", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            confirm_capture(self.capture, ORDER_DATE, self.rows())
        self.assert_nothing_saved()

    # 8. 모두 제외해도 확정됨 (재고는 0건)
    def test_all_excluded_is_confirmed(self):
        rows = [
            {"capture_item_id": row["capture_item_id"], "is_excluded": True} for row in self.rows()
        ]

        self.assertEqual(confirm_capture(self.capture, ORDER_DATE, rows), [])
        self.capture.refresh_from_db()
        self.assertEqual(self.capture.status, Capture.Status.CONFIRMED)

    # 0. 냉동 여부: 화면에서 보내지 않으면 인식한 값, 보내면 고른 값
    def test_frozen_uses_prediction_or_choice(self):
        CaptureItem.objects.filter(capture=self.capture).update(predicted_is_frozen=True)
        rows = self.rows()
        rows[0]["is_frozen"] = False

        onion, zucchini = confirm_capture(self.capture, ORDER_DATE, rows)

        self.assertFalse(onion.is_frozen)
        self.assertTrue(zucchini.is_frozen)


# 별칭 누적 (record_alias): (지금 재료, 횟수) + 확정한 재료 → (재료, 횟수)
class RecordAliasTests(ConfirmTestBase):
    def check(self, before, chosen, after):
        ProductAlias.objects.all().delete()
        if before:
            ingredient, count = before
            ProductAlias.objects.create(
                alias_text="인큐 호박", ingredient=ingredient, source="seed", confirmed_count=count
            )
        record_alias("인큐 호박, 1개", chosen)

        alias = ProductAlias.objects.get()
        self.assertEqual(
            (alias.alias_text, alias.ingredient, alias.confirmed_count), ("인큐 호박", *after)
        )
        return alias

    # 9. 처음 보는 상품명 → 새로 만들고 1회
    def test_new_alias(self):
        alias = self.check(None, self.zucchini, (self.zucchini, 1))
        self.assertEqual(alias.source, "user")

    # 10. 같은 재료 → +1
    def test_same_ingredient_adds_one(self):
        self.check((self.zucchini, 2), self.zucchini, (self.zucchini, 3))

    # 11. 다른 재료, 아직 남음 → 재료는 그대로 -1
    def test_different_ingredient_subtracts_one(self):
        self.check((self.zucchini, 2), self.onion, (self.zucchini, 1))

    # 12. 다른 재료, 0이 됨 → 새 재료로 바꾸고 1회
    def test_replaces_when_count_reaches_zero(self):
        alias = self.check((self.zucchini, 1), self.onion, (self.onion, 1))
        self.assertEqual(alias.source, "user")

    # 13. 아무도 확정하지 않은 별칭(0회) → 바로 교체 (음수가 되지 않음)
    def test_replaces_unconfirmed_alias(self):
        self.check((self.zucchini, 0), self.onion, (self.onion, 1))

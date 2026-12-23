"""
캡처 확정 API(INV-02) 테스트입니다. (POST /captures/{id}/confirm/)
저장 규칙은 test_confirm.py에서 확인하고, 여기서는 요청 검증·권한·응답 모양을 봅니다.
"""

from datetime import date

import time_machine
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from inventory.models import InventoryItem

from .models import Capture, CaptureItem
from .test_confirm import ConfirmTestBase


class ConfirmApiTestBase(ConfirmTestBase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    # 화면이 보내는 요청: 양파는 예측 그대로, 애호박은 검색으로 고름, 키친타월은 제외
    def body(self, **changes):
        return {
            "purchase_date": "2026-12-18",
            "items": [
                {
                    "capture_item_id": self.onion_line.pk,
                    "is_excluded": False,
                    "ingredient_id": self.onion.pk,
                },
                {
                    "capture_item_id": self.zucchini_line.pk,
                    "is_excluded": False,
                    "group_id": self.zucchini.group_id,
                },
                {"capture_item_id": self.towel_line.pk, "is_excluded": True},
            ],
            **changes,
        }

    # 주소는 reverse()가 아니라 명세의 글자 그대로 (끝 / 누락도 잡히게)
    def confirm(self, body=None, capture=None):
        capture = capture or self.capture
        return self.client.post(
            f"/api/v1/captures/{capture.pk}/confirm/", body or self.body(), format="json"
        )


# 요청 검증·권한·응답
@time_machine.travel("2026-12-22T12:00:00+09:00", tick=False)
class CaptureConfirmApiTests(ConfirmApiTestBase):
    def assert_field_error(self, response, field):
        self.assertEqual(response.status_code, 400)
        self.assertIn(field, response.data["error"]["fields"])
        self.assertEqual(InventoryItem.objects.count(), 0)

    # 0. 냉동 여부: 고른 값으로 저장, 참·거짓이 아니면 400
    def test_is_frozen(self):
        body = self.body()
        body["items"][0]["is_frozen"] = "글쎄"
        self.assert_field_error(self.confirm(body), "items.0.is_frozen")

        body["items"][0]["is_frozen"] = True
        self.assertEqual(self.confirm(body).status_code, 201)
        frozen = InventoryItem.objects.order_by("item_id").values_list("is_frozen", flat=True)
        self.assertEqual(list(frozen), [True, False])

    # 1. 성공: 응답 모양, 그룹으로 고른 재료는 대표 표준 재료로 저장
    def test_confirm(self):
        response = self.confirm()

        self.assertEqual(response.status_code, 201)
        items = list(InventoryItem.objects.order_by("item_id"))
        self.assertEqual([item.ingredient for item in items], [self.onion, self.zucchini])
        self.assertEqual(
            response.json(),
            {
                "capture_id": self.capture.pk,
                "status": "confirmed",
                "created_items": [
                    {
                        "item_id": item.pk,
                        "event_id": item.events.get().pk,
                        "ingredient_name": item.ingredient.ingredient_name,
                        "purchase_date": "2026-12-18",
                    }
                    for item in items
                ],
                "warnings": [],
                "badges_earned": [
                    {
                        "code": "first_capture",
                        "name": "첫 캡처 등록",
                        "icon": "capture",
                        "category": "feature",
                        "bonus_points": 0,
                    }
                ],
            },
        )

    # 2. 재료를 고르지 않은 품목 → 400, 몇 번째 품목인지 표시
    def test_ingredient_required(self):
        body = self.body()
        del body["items"][1]["group_id"]
        self.assert_field_error(self.confirm(body), "items.1.ingredient_id")

    # 3. 둘 다 보냄 / 없는 재료 → 400
    def test_invalid_ingredient(self):
        body = self.body()
        body["items"][0]["group_id"] = self.onion.group_id
        self.assert_field_error(self.confirm(body), "items.0.ingredient_id")

        body = self.body()
        body["items"][1]["group_id"] = 999999
        self.assert_field_error(self.confirm(body), "items.1.group_id")

    # 4. 구매일: 오늘은 가능, 내일과 빈 값은 400
    def test_purchase_date(self):
        self.assert_field_error(
            self.confirm(self.body(purchase_date="2026-12-23")), "purchase_date"
        )
        self.assert_field_error(self.confirm(self.body(purchase_date=None)), "purchase_date")
        self.assertEqual(self.confirm(self.body(purchase_date="2026-12-22")).status_code, 201)

    # 5. 품목이 빠지면 400
    def test_missing_item(self):
        body = self.body()
        body["items"].pop()
        self.assert_field_error(self.confirm(body), "items")

    # 6. 두 번 저장 → 409
    def test_second_confirm_conflicts(self):
        self.confirm()
        response = self.confirm()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["code"], "conflict")
        self.assertEqual(InventoryItem.objects.count(), 2)

    # 7. 다른 사람의 캡처 → 404, 비로그인 → 401
    def test_permission(self):
        other = get_user_model().objects.create_user(
            email="confirm-other@example.com", password="pass1234!", nickname="다른확정"
        )
        self.client.force_authenticate(user=other)
        self.assertEqual(self.confirm().status_code, 404)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.confirm().status_code, 401)


# 같은 주문 경고 (possible_duplicate_order): 저장은 되고 경고만
class SameOrderWarningTests(ConfirmApiTestBase):
    # 이미 확정한 캡처 하나 만들기 (개수만 다른 상품명도 같은 품목)
    def make_confirmed(
        self, purchase_date=date(2026, 12, 18), names=("국내산 양파, 300g, 1개", "인큐 호박")
    ):
        capture = Capture.objects.create(
            user=self.user, image_hash="c" * 64, status="confirmed", purchase_date=purchase_date
        )
        for name in names:
            CaptureItem.objects.create(capture=capture, raw_product_name=name)

    def test_same_date_and_items_warns(self):
        self.make_confirmed()
        response = self.confirm()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["warnings"], ["possible_duplicate_order"])

    def test_different_date_or_items_does_not_warn(self):
        self.make_confirmed(purchase_date=date(2026, 12, 17))
        self.make_confirmed(names=("국내산 양파, 300g",))
        self.assertEqual(self.confirm().data["warnings"], [])

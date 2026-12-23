"""
확정한 캡처에 빠뜨린 품목을 추가하는 API(INV-02) 테스트입니다. (POST /captures/{id}/add-items/)
처음 확정: 양파만 넣고 애호박·키친타월은 제외한 상태에서 시작합니다.
"""

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from ingredients.models import ProductAlias
from inventory.models import InventoryItem

from .models import Capture
from .services import confirm_capture
from .test_confirm import ORDER_DATE, ConfirmTestBase


class CaptureAddItemsApiTests(ConfirmTestBase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        rows = self.rows()
        rows[1] = {"capture_item_id": self.zucchini_line.pk, "is_excluded": True}
        confirm_capture(self.capture, ORDER_DATE, rows)

    def add(self, *lines, **ingredient):
        items = [{"capture_item_id": line.pk, **ingredient} for line in lines]
        return self.client.post(
            f"/api/v1/captures/{self.capture.pk}/add-items/", {"items": items}, format="json"
        )

    # 품목별 is_registered (캡처 조회 응답)
    def registered(self):
        data = self.client.get(f"/api/v1/captures/{self.capture.pk}/").data
        return [item["is_registered"] for item in data["items"]]

    # 1. 빠뜨린 품목만 추가, 넣은 날짜는 처음 구매일, 별칭도 누적
    def test_adds_missing_item(self):
        self.assertEqual(self.registered(), [True, False, False])

        response = self.add(self.zucchini_line, group_id=self.zucchini.group_id)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data["created_items"]), 1)
        self.assertEqual(self.registered(), [True, True, False])
        item = InventoryItem.objects.get(capture_item=self.zucchini_line)
        self.assertEqual((item.ingredient, item.purchase_date), (self.zucchini, ORDER_DATE))
        self.zucchini_line.refresh_from_db()
        self.assertFalse(self.zucchini_line.is_excluded)
        self.assertEqual(ProductAlias.objects.get(alias_text="인큐 호박").ingredient, self.zucchini)

    # 추가할 때도 화면에서 고른 냉동 여부로 저장
    def test_adds_frozen_item(self):
        self.add(self.zucchini_line, ingredient_id=self.zucchini.pk, is_frozen=True)

        self.assertTrue(InventoryItem.objects.get(capture_item=self.zucchini_line).is_frozen)

    # 2. 이미 등록된 품목이 섞이면 409, 아무것도 추가되지 않음 (두 번 눌러도 마찬가지)
    def test_registered_item_conflicts(self):
        response = self.add(self.onion_line, self.zucchini_line, ingredient_id=self.zucchini.pk)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(InventoryItem.objects.count(), 1)

        self.add(self.zucchini_line, ingredient_id=self.zucchini.pk)
        second = self.add(self.zucchini_line, ingredient_id=self.zucchini.pk)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(InventoryItem.objects.count(), 2)

    # 3. 다 쓴 재료는 잠긴 채로, 등록 취소한 재료만 다시 넣을 수 있음
    def test_only_cancelled_item_can_be_added_again(self):
        InventoryItem.objects.update(status="used_up")
        self.assertEqual(self.add(self.onion_line, ingredient_id=self.onion.pk).status_code, 409)

        InventoryItem.objects.update(status="cancelled")
        self.assertEqual(self.registered(), [False, False, False])
        self.assertEqual(self.add(self.onion_line, ingredient_id=self.onion.pk).status_code, 201)

    # 4. 입력 오류: 재료 없음, 빈 목록, 같은 품목 두 번, 다른 캡처의 품목
    def test_invalid_items(self):
        response = self.add(self.zucchini_line)
        self.assertEqual(response.status_code, 400)
        self.assertIn("items.0.ingredient_id", response.data["error"]["fields"])
        self.assertEqual(self.add().status_code, 400)
        twice = self.add(self.zucchini_line, self.zucchini_line, ingredient_id=self.zucchini.pk)
        self.assertEqual(twice.status_code, 400)

        other = Capture.objects.create(user=self.user, image_hash="d" * 64, status="confirmed")
        other_line = other.items.create(raw_product_name="두부")
        self.assertEqual(self.add(other_line, ingredient_id=self.onion.pk).status_code, 400)
        self.assertEqual(InventoryItem.objects.count(), 1)

    # 5. 아직 확정하지 않은 캡처 409, 다른 사람의 캡처 404
    def test_status_and_permission(self):
        Capture.objects.filter(pk=self.capture.pk).update(status="recognized")
        response = self.add(self.zucchini_line, ingredient_id=self.zucchini.pk)
        self.assertEqual(response.status_code, 409)

        other = get_user_model().objects.create_user(
            email="add-other@example.com", password="pass1234!", nickname="다른추가"
        )
        self.client.force_authenticate(user=other)
        self.assertEqual(self.add(self.zucchini_line).status_code, 404)

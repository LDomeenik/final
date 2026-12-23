"""
장보기 메모 API 테스트입니다. (REC-08)
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import time_machine
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient, APITestCase

from ingredients.models import Ingredient, IngredientGroup
from inventory.services import create_inventory_items, turn_off_group

from .models import ShoppingMemo

URL = "/api/v1/shopping-memos/"


# 한국 시간 문자열 -> 시각
def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo("Asia/Seoul"))


class ShoppingTestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.me = cls.create_user("나")
        cls.other = cls.create_user("남")
        cls.tofu = IngredientGroup.objects.create(group_name="두부", category="가공식품")
        cls.kimchi = IngredientGroup.objects.create(group_name="김치", category="가공식품")
        for group in (cls.tofu, cls.kimchi):
            Ingredient.objects.create(group=group, ingredient_name=group.group_name)

    def setUp(self):
        self.client.force_authenticate(self.me)

    @staticmethod
    def create_user(nickname):
        return get_user_model().objects.create_user(
            email=f"{nickname}@example.com", password="pass1234!", nickname=nickname
        )

    def add(self, **body):
        return self.client.post(URL, body, format="json")

    def set_done(self, memo_id, is_done):
        return self.client.patch(f"{URL}{memo_id}/", {"is_done": is_done}, format="json")

    def test_처음_체크하면_장보기_뱃지(self):
        memo = self.client.post(URL, {"name": "휴지"}, format="json").json()
        self.assertEqual(self.set_done(memo["memo_id"], False).json()["badges_earned"], [])
        badges = self.set_done(memo["memo_id"], True).json()["badges_earned"]
        self.assertEqual([badge["code"] for badge in badges], ["first_shopping"])
        self.assertEqual(self.set_done(memo["memo_id"], True).json()["badges_earned"], [])

    def names(self, key):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200, response.data)
        return [row.get("name") or row["group_name"] for row in response.data[key]]


class AddMemoTests(ShoppingTestBase):
    def test_재료_그룹으로_추가(self):
        response = self.add(group_id=self.tofu.group_id)

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["name"], "두부")
        self.assertEqual(response.data["group_id"], self.tofu.group_id)
        self.assertEqual((response.data["is_done"], response.data["done_at"]), (False, None))

    def test_목록에_없는_물건은_그룹_없이_저장(self):
        response = self.add(name="  키친   타월 ")

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual((response.data["name"], response.data["group_id"]), ("키친 타월", None))

    def test_직접_적은_이름이_재료_이름과_같으면_그룹에_연결(self):
        response = self.add(name="두부")

        self.assertEqual(response.data["group_id"], self.tofu.group_id)

    def test_이미_살_것에_있으면_새로_만들지_않음(self):
        first = self.add(group_id=self.tofu.group_id)
        second = self.add(name="두부")

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["memo_id"], first.data["memo_id"])
        self.assertEqual(ShoppingMemo.objects.count(), 1)

    def test_산_재료는_다시_추가할_수_있음(self):
        memo_id = self.add(name="두부").data["memo_id"]
        self.set_done(memo_id, True)

        self.assertEqual(self.add(name="두부").status_code, 201)
        self.assertEqual((self.names("todo"), self.names("done")), (["두부"], ["두부"]))

    def test_다른_사용자와는_따로(self):
        ShoppingMemo.objects.create(user=self.other, name="두부", group=self.tofu)

        self.assertEqual(self.add(name="두부").status_code, 201)
        self.assertEqual(self.names("todo"), ["두부"])

    def test_입력_오류(self):
        cases = [
            {},
            {"name": "   "},
            {"name": "가" * 51},
            {"group_id": 999999},
            {"group_id": self.tofu.group_id, "name": "두부"},
        ]
        for body in cases:
            with self.subTest(body=body):
                response = self.add(**body)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["error"]["code"], "validation_error")
        self.assertFalse(ShoppingMemo.objects.exists())

    def test_DB에서도_살_것의_이름은_하나만(self):
        ShoppingMemo.objects.create(user=self.me, name="두부")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ShoppingMemo.objects.create(user=self.me, name="두부")


class UpdateMemoTests(ShoppingTestBase):
    def test_샀음_표시와_해제(self):
        memo_id = self.add(name="두부").data["memo_id"]

        done = self.set_done(memo_id, True)
        self.assertTrue(done.data["is_done"])
        self.assertIsNotNone(done.data["done_at"])
        self.assertEqual((self.names("todo"), self.names("done")), ([], ["두부"]))

        undone = self.set_done(memo_id, False)
        self.assertEqual((undone.data["is_done"], undone.data["done_at"]), (False, None))
        self.assertEqual((self.names("todo"), self.names("done")), (["두부"], []))

    def test_다시_표시해도_산_시각은_그대로(self):
        memo_id = self.add(name="두부").data["memo_id"]
        first = self.set_done(memo_id, True).data["done_at"]

        self.assertEqual(self.set_done(memo_id, True).data["done_at"], first)

    def test_해제할_때_같은_재료가_살_것에_있으면_409(self):
        memo_id = self.add(name="두부").data["memo_id"]
        self.set_done(memo_id, True)
        self.add(name="두부")

        response = self.set_done(memo_id, False)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["error"]["message"], "같은 재료가 이미 살 것에 있어요.")
        self.assertTrue(ShoppingMemo.objects.get(memo_id=memo_id).is_done)

    def test_삭제(self):
        memo_id = self.add(name="두부").data["memo_id"]

        self.assertEqual(self.client.delete(f"{URL}{memo_id}/").status_code, 204)
        self.assertFalse(ShoppingMemo.objects.exists())

    def test_남의_메모는_404(self):
        memo = ShoppingMemo.objects.create(user=self.other, name="두부")

        self.assertEqual(self.set_done(memo.memo_id, True).status_code, 404)
        self.assertEqual(self.client.delete(f"{URL}{memo.memo_id}/").status_code, 404)
        memo.refresh_from_db()
        self.assertFalse(memo.is_done)

    def test_로그인_필요(self):
        guest = APIClient()
        self.assertEqual(guest.get(URL).status_code, 401)
        self.assertEqual(guest.post(URL, {"name": "두부"}, format="json").status_code, 401)


# 최근에 다 쓴 재료 (12-23 낮 12시 기준)
class RebuyTests(ShoppingTestBase):
    def setUp(self):
        super().setUp()
        traveller = time_machine.travel(at("2026-12-23 12:00"), tick=False)
        traveller.start()
        self.addCleanup(traveller.stop)

    # 그 시각에 재료를 넣고 전부 없음 처리
    def finish(self, group, text, user=None):
        user = user or self.me
        with time_machine.travel(at(text), tick=False):
            self.put(group, user)
            turn_off_group(user, group)

    def put(self, group, user=None):
        ingredient = Ingredient.objects.get(group=group)
        create_inventory_items(
            user or self.me, [{"ingredient": ingredient, "purchase_date": date(2026, 12, 1)}]
        )

    def test_최근에_다_쓴_순서로(self):
        self.finish(self.tofu, "2026-12-20 12:00")
        self.finish(self.kimchi, "2026-12-22 12:00")

        self.assertEqual(self.names("rebuy_groups"), ["김치", "두부"])

    def test_14일이_지났거나_다시_넣었거나_남의_재료면_없음(self):
        self.finish(self.tofu, "2026-12-09 12:00")
        self.finish(self.kimchi, "2026-12-22 12:00")
        self.put(self.kimchi)
        self.finish(self.tofu, "2026-12-22 12:00", user=self.other)

        self.assertEqual(self.names("rebuy_groups"), [])

    def test_살_것에_담으면_빠지고_지우면_다시_나옴(self):
        self.finish(self.tofu, "2026-12-22 12:00")
        memo_id = self.add(group_id=self.tofu.group_id).data["memo_id"]
        self.assertEqual(self.names("rebuy_groups"), [])

        self.client.delete(f"{URL}{memo_id}/")
        self.assertEqual(self.names("rebuy_groups"), ["두부"])

    def test_다_쓴_뒤에_산_재료는_다시_권하지_않음(self):
        self.finish(self.tofu, "2026-12-22 12:00")
        self.set_done(self.add(group_id=self.tofu.group_id).data["memo_id"], True)

        self.assertEqual(self.names("rebuy_groups"), [])

    def test_산_뒤에_또_다_썼으면_다시_나옴(self):
        with time_machine.travel(at("2026-12-20 12:00"), tick=False):
            self.set_done(self.add(group_id=self.tofu.group_id).data["memo_id"], True)
        self.finish(self.tofu, "2026-12-22 12:00")

        self.assertEqual(self.names("rebuy_groups"), ["두부"])


class DoneLimitTests(ShoppingTestBase):
    def test_산_것은_최근_20개만(self):
        for number in range(22):
            with time_machine.travel(at(f"2026-12-22 12:{number:02}"), tick=False):
                self.set_done(self.add(name=f"물건{number}").data["memo_id"], True)

        names = self.names("done")

        self.assertEqual((len(names), names[0], names[-1]), (20, "물건21", "물건2"))

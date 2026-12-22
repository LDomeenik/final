"""
나눔 게시판(COM-05·06) 목록·작성·수정·거래 상태 테스트입니다.
"""

from datetime import timedelta

from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Region
from ingredients.models import Ingredient, IngredientGroup
from inventory.models import InventoryEvent, InventoryItem
from scores.models import ScoreEvent

from .models import Post, ShareDetail
from .test_posts import BragTestBase
from .tests import BASE_TIME


class ShareTestBase(BragTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.region = Region.objects.create(
            region_code="11110", sido_name="서울특별시", sigungu_name="종로구"
        )
        cls.far_region = Region.objects.create(
            region_code="26110", sido_name="부산광역시", sigungu_name="중구"
        )
        cls.user.region = cls.region
        cls.user.save()
        group = IngredientGroup.objects.create(group_name="두부", category="기타")
        cls.tofu = Ingredient.objects.create(group=group, ingredient_name="두부")

    def client_of(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def make_item(self, user=None, **values):
        return InventoryItem.objects.create(
            user=user or self.user, ingredient=self.tofu, purchase_date="2026-12-20", **values
        )

    def make_share(self, author=None, minutes=0, **values):
        post = Post.objects.create(
            author=author or self.user, board=Post.Board.SHARE, content="나눔 본문"
        )
        detail = {"title": "두부 나눔해요", "share_type": "give", "region": self.region}
        detail.update(values)
        ShareDetail.objects.create(post=post, **detail)
        created_at = BASE_TIME + timedelta(minutes=minutes)
        Post.objects.filter(pk=post.pk).update(created_at=created_at)
        return post

    def create(self, user=None, **changes):
        body = {"title": "두부 나눔해요", "content": "한 모 남아요", "share_type": "give"}
        body.update(changes)
        return self.client_of(user or self.user).post(reverse("share_list"), body, format="json")

    def change_status(self, post, trade_status, user=None):
        return self.client_of(user or self.user).post(
            reverse("trade_status", args=[post.pk]), {"trade_status": trade_status}, format="json"
        )

    def get_ids(self, response):
        self.assertEqual(response.status_code, 200, response.data)
        ids = []
        for row in response.data["results"]:
            ids.append(row["post_id"])
        return ids


class ShareListTests(ShareTestBase):
    def get_list(self, user=None, **params):
        return self.client_of(user or self.user).get(reverse("share_list"), params)

    def test_목록_한_줄의_모양(self):
        post = self.make_share(self.other)
        self.client.post(reverse("post_reaction", args=[post.pk]))
        self.client.post(reverse("comment_list", args=[post.pk]), {"content": "저요"})

        response = self.get_list()

        self.assertEqual(
            dict(response.data["results"][0]),
            {
                "post_id": post.pk,
                "title": "두부 나눔해요",
                "share_type": "give",
                "thumbnail_url": None,
                "region": {
                    "region_code": "11110",
                    "sido_name": "서울특별시",
                    "sigungu_name": "종로구",
                },
                "trade_status": "open",
                "interest_cnt": 1,
                "comment_cnt": 1,
                "created_at": "2026-12-20T12:00:00+09:00",
            },
        )
        self.assertEqual(response.data["region"]["region_code"], "11110")
        self.assertFalse(response.data["region_required"])

    def test_기본은_내_지역이고_다른_지역이나_전체를_고를_수_있음(self):
        near = self.make_share(self.other)
        far = self.make_share(self.other, minutes=1, region=self.far_region)

        self.assertEqual(self.get_ids(self.get_list()), [near.pk])
        self.assertEqual(self.get_ids(self.get_list(region_code="26110")), [far.pk])
        self.assertEqual(self.get_ids(self.get_list(region_code="all")), [far.pk, near.pk])

    def test_활동_지역이_없으면_전체를_보여_주고_알려_줌(self):
        near = self.make_share()
        far = self.make_share(minutes=1, region=self.far_region)

        response = self.get_list(self.other)

        self.assertEqual(self.get_ids(response), [far.pk, near.pk])
        self.assertTrue(response.data["region_required"])
        self.assertIsNone(response.data["region"])

    def test_완료된_글은_최신이어도_아래로_가고_페이지가_이어짐(self):
        done = self.make_share(minutes=100, trade_status="done")
        old_done = self.make_share(minutes=50, trade_status="done")
        expected = []
        for number in range(11):
            expected.insert(0, self.make_share(minutes=number).pk)
        expected += [done.pk, old_done.pk]

        first = self.get_list()
        second = self.get_list(cursor=first.data["next"])

        self.assertEqual(self.get_ids(first) + self.get_ids(second), expected)
        self.assertFalse(second.data["has_next"])

    def test_거래_상태와_방식으로_거름(self):
        give = self.make_share()
        exchange = self.make_share(minutes=1, share_type="exchange", trade_status="reserved")

        self.assertEqual(self.get_ids(self.get_list(trade_status="open")), [give.pk])
        self.assertEqual(self.get_ids(self.get_list(share_type="exchange")), [exchange.pk])

    def test_삭제된_글과_피드_글은_빠짐(self):
        self.make_post()
        deleted = self.make_share()
        Post.objects.filter(pk=deleted.pk).update(is_deleted=True)
        self.assertEqual(self.get_ids(self.get_list()), [])

    def test_피드에는_나눔_글이_섞이지_않음(self):
        self.make_share()
        self.assertEqual(self.get_ids(self.client.get(reverse("feed_list"))), [])

    def test_잘못된_조건은_400(self):
        for params in [
            {"region_code": "99999"},
            {"trade_status": "closed"},
            {"share_type": "sell"},
        ]:
            with self.subTest(params=params):
                self.assertEqual(self.get_list(**params).status_code, 400)

    def test_비회원은_401(self):
        self.assertEqual(APIClient().get(reverse("share_list")).status_code, 401)

    def test_글이_늘어도_쿼리_수가_같음(self):
        self.make_share(item=self.make_item())
        with self.assertNumQueries(2):  # 글, 사진
            self.client.get(reverse("share_list"))
        for number in range(1, 5):
            self.make_share(minutes=number, item=self.make_item())
        with self.assertNumQueries(2):
            self.client.get(reverse("share_list"))


class PrivateShareTests(ShareTestBase):
    def test_비공개_계정의_나눔_글은_모두에게_보임(self):
        post = self.make_share(self.private)

        self.assertEqual(self.get_ids(self.client.get(reverse("share_list"))), [post.pk])
        self.assertEqual(self.client.get(reverse("post_detail", args=[post.pk])).status_code, 200)
        reaction = self.client.post(reverse("post_reaction", args=[post.pk]))
        self.assertEqual(reaction.data, {"is_reacted": True, "reaction_cnt": 1})
        comment = self.client.post(reverse("comment_list", args=[post.pk]), {"content": "저요"})
        self.assertEqual(comment.status_code, 201)

    def test_비공개_프로필에서는_나눔_글만_보임(self):
        self.make_post(self.private)
        post = self.make_share(self.private)
        url = reverse("user_post_list", args=[self.private.id])

        self.assertEqual(self.get_ids(self.client.get(url)), [])
        self.assertEqual(self.get_ids(self.client.get(url, {"board": "share"})), [post.pk])
        self.assertEqual(self.client.get(url, {"board": "qna"}).status_code, 400)


class ShareWriteTests(ShareTestBase):
    def test_작성하면_상세를_돌려줌(self):
        item = self.make_item()
        response = self.create(item_id=item.item_id, image_paths=[self.make_image(1)])

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["board"], "share")
        self.assertIsNone(response.data["feed"])
        self.assertEqual(
            response.data["share"],
            {
                "title": "두부 나눔해요",
                "share_type": "give",
                "region": {
                    "region_code": "11110",
                    "sido_name": "서울특별시",
                    "sigungu_name": "종로구",
                },
                "trade_status": "open",
                "item": {"item_id": item.item_id, "ingredient_name": "두부", "is_active": True},
            },
        )

    def test_사진과_재고_없이도_작성됨(self):
        response = self.create()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["images"], [])
        self.assertIsNone(response.data["share"]["item"])

    def test_잘못된_값은_400(self):
        cases = [
            ("title", {"title": " "}),
            ("title", {"title": "가" * 51}),
            ("content", {"content": ""}),
            ("share_type", {"share_type": "sell"}),
            ("region_code", {"region_code": "99999"}),
            ("region_code", {"region_code": None}),
            ("image_paths", {"image_paths": self.make_images(6)}),
            ("image_paths", {"image_paths": [self.make_image(1, user=self.other)]}),
        ]
        for field, changes in cases:
            with self.subTest(field=field, changes=changes):
                response = self.create(**changes)
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data["error"]["fields"])
        self.assertFalse(Post.objects.exists())

    def test_활동_지역이_없으면_지역을_꼭_골라야_함(self):
        response = self.create(self.other)
        self.assertEqual(response.status_code, 400)
        self.assertIn("region_code", response.data["error"]["fields"])
        self.assertEqual(self.create(self.other, region_code="26110").status_code, 201)

    def test_연결할_수_없는_재고(self):
        used = self.make_item(status="used_up")
        sharing = self.make_item()
        self.create(item_id=sharing.item_id)
        others = self.make_item(self.other)

        self.assertEqual(self.create(item_id=used.item_id).status_code, 409)
        self.assertEqual(self.create(item_id=sharing.item_id).status_code, 409)
        self.assertEqual(self.create(item_id=others.item_id).status_code, 404)
        self.assertEqual(Post.objects.count(), 1)

    def test_나눔_글을_지우면_재고는_그대로고_다시_올릴_수_있음(self):
        item = self.make_item()
        post_id = self.create(item_id=item.item_id).data["post_id"]

        url = reverse("post_detail", args=[post_id])
        self.assertEqual(self.client.delete(url).status_code, 204)

        item.refresh_from_db()
        self.assertEqual(item.status, "active")
        self.assertEqual(self.create(item_id=item.item_id).status_code, 201)

    def test_보낸_값만_수정하고_거래_상태와_재고는_그대로(self):
        item = self.make_item()
        post = self.make_share(item=item)
        url = reverse("post_detail", args=[post.pk])

        response = self.client.patch(
            url,
            {"title": "두부 교환", "region_code": "26110", "trade_status": "done", "item_id": None},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["content"], "나눔 본문")
        share = response.data["share"]
        self.assertEqual(share["title"], "두부 교환")
        self.assertEqual(share["share_type"], "give")
        self.assertEqual(share["region"]["region_code"], "26110")
        self.assertEqual(share["trade_status"], "open")
        self.assertEqual(share["item"]["item_id"], item.item_id)

    def test_사진을_모두_뺄_수_있음(self):
        post_id = self.create(image_paths=[self.make_image(1)]).data["post_id"]
        url = reverse("post_detail", args=[post_id])

        response = self.client.patch(url, {"content": "수정"}, format="json")
        self.assertEqual(len(response.data["images"]), 1)
        response = self.client.patch(url, {"image_paths": []}, format="json")
        self.assertEqual(response.data["images"], [])

    def test_남의_글은_수정도_상태_변경도_403(self):
        post = self.make_share(self.other)
        url = reverse("post_detail", args=[post.pk])
        self.assertEqual(self.client.patch(url, {"title": "내 글"}).status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.change_status(post, "done").status_code, 403)

    def test_내_재료_목록에_나눔_중_표시(self):
        item = self.make_item()
        post = self.make_share(item=item)
        url = reverse("inventory_item_list")

        self.assertTrue(self.client.get(url).data["results"][0]["is_sharing"])
        Post.objects.filter(pk=post.pk).update(is_deleted=True)
        self.assertFalse(self.client.get(url).data["results"][0]["is_sharing"])


class TradeStatusTests(ShareTestBase):
    def test_예약했다가_되돌릴_수_있음(self):
        post = self.make_share(item=self.make_item())
        for trade_status in ["reserved", "open"]:
            response = self.change_status(post, trade_status)
            self.assertEqual(
                response.data,
                {
                    "trade_status": trade_status,
                    "item_status": "active",
                    "score": None,
                    "badges_earned": [],
                },
            )

    def test_완료하면_재고가_없음_처리되고_점수를_받음(self):
        item = self.make_item()
        post = self.make_share(item=item)

        response = self.change_status(post, "done")

        self.assertEqual(response.data["item_status"], "shared")
        self.assertEqual(response.data["score"]["delta"], 3)
        self.assertEqual(response.data["score"]["reason"], "두부 나눔 완료")
        event = InventoryEvent.objects.get(item=item)
        self.assertEqual(event.event_type, "shared")
        self.assertEqual(ScoreEvent.objects.get(rule__code="shared_done").inventory_event, event)
        self.assertIsNotNone(ShareDetail.objects.get(pk=post.pk).done_at)

    def test_완료한_뒤에는_바꿀_수_없고_점수도_한_번만(self):
        post = self.make_share(item=self.make_item())
        self.change_status(post, "done")
        for trade_status in ["done", "open"]:
            self.assertEqual(self.change_status(post, trade_status).status_code, 409)
        # 나눔 점수와 첫 나눔 뱃지 보너스가 한 번씩
        codes = ScoreEvent.objects.values_list("rule__code", flat=True)
        self.assertEqual(sorted(codes), ["badge_bonus", "shared_done"])

    def test_재고가_먼저_처리됐으면_점수_없이_완료됨(self):
        item = self.make_item(status="used_up")
        post = self.make_share(item=item)

        response = self.change_status(post, "done")

        self.assertEqual(response.data["trade_status"], "done")
        self.assertEqual(response.data["item_status"], "used_up")
        self.assertIsNone(response.data["score"])
        self.assertFalse(InventoryEvent.objects.filter(item=item).exists())
        self.assertFalse(ScoreEvent.objects.filter(rule__code="shared_done").exists())

    def test_재고를_연결하지_않은_글도_완료할_수_있음(self):
        response = self.change_status(self.make_share(), "done")
        self.assertIsNone(response.data["item_status"])
        self.assertIsNone(response.data["score"])

    def test_피드_글과_모르는_상태(self):
        self.assertEqual(self.change_status(self.make_post(), "done").status_code, 404)
        self.assertEqual(self.change_status(self.make_share(), "closed").status_code, 400)

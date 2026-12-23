"""
피드 목록(COM-01)과 예시 데이터 명령 테스트입니다.
"""

import uuid
from datetime import datetime, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Region
from common.test_uploads import MediaTestCase
from ingredients.models import IngredientGroup
from recipes.models import Recipe, RecipeCompletion

from .models import Comment, FeedDetail, Post, PostImage, PostReaction, ShareDetail

BASE_TIME = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.get_fixed_timezone(540))


# 커뮤니티 테스트 공통 준비: 공개 사용자 2명, 비공개 사용자 1명, 레시피 1개
class CommunityTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="com@example.com", password="pass1234!", nickname="나"
        )
        cls.other = User.objects.create_user(
            email="com-other@example.com", password="pass1234!", nickname="이웃"
        )
        cls.private = User.objects.create_user(
            email="com-private@example.com",
            password="pass1234!",
            nickname="비공개",
            is_public=False,
        )
        cls.recipe = Recipe.objects.create(
            source=Recipe.Source.PUBLIC, recipe_name="두부조림", is_recommendable=False
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    # 글 하나 만들기 (minutes: 기준 시각에서 몇 분 뒤에 쓴 글인지)
    def make_post(
        self, author=None, content="본문", minutes=0, feed_type="brag", completion=None, images=1
    ):
        post = Post.objects.create(
            author=author or self.user, board=Post.Board.FEED, content=content
        )
        recipe = None
        if completion is not None:
            recipe = completion.recipe
        FeedDetail.objects.create(
            post=post, feed_type=feed_type, completion=completion, recipe=recipe
        )
        for order in range(1, images + 1):
            PostImage.objects.create(
                post=post,
                image_path=f"uploads/post/{post.author_id}/{post.post_id}-{order}.png",
                sort_order=order,
            )
        # created_at은 저장할 때 지금 시각으로 채워지므로 따로 바꿈
        created_at = BASE_TIME + timedelta(minutes=minutes)
        Post.objects.filter(pk=post.pk).update(created_at=created_at)
        post.refresh_from_db()
        return post

    def make_completion(self, user=None, use_first_used_cnt=2):
        return RecipeCompletion.objects.create(
            user=user or self.user,
            recipe=self.recipe,
            request_key=uuid.uuid4(),
            use_first_used_cnt=use_first_used_cnt,
        )


class FeedListTests(CommunityTestBase):
    def get_feed(self, **params):
        return self.client.get(reverse("feed_list"), params)

    def get_ids(self, response):
        ids = []
        for card in response.data["results"]:
            ids.append(card["post_id"])
        return ids

    def test_카드_응답_모양(self):
        completion = self.make_completion(self.other, use_first_used_cnt=2)
        post = self.make_post(self.other, "두부조림 완성", completion=completion, images=2)

        response = self.get_feed()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["results"][0],
            {
                "post_id": post.post_id,
                "author": {"id": self.other.id, "nickname": "이웃", "profile_image_url": None},
                "feed_type": "brag",
                "thumbnail_url": (
                    f"http://testserver/media/uploads/post/{self.other.id}/{post.post_id}-1.png"
                ),
                "content_preview": "두부조림 완성",
                "completion_badge": {"use_first_used_cnt": 2},
                "badge_tags": [],
                "recipe": {"recipe_id": self.recipe.recipe_id, "recipe_name": "두부조림"},
                "like_cnt": 0,
                "comment_cnt": 0,
                "is_liked": False,
                "created_at": "2026-12-20T12:00:00+09:00",
            },
        )

    def test_완료_기록이_없으면_배지와_레시피는_null(self):
        self.make_post()
        card = self.get_feed().data["results"][0]
        self.assertIsNone(card["completion_badge"])
        self.assertIsNone(card["recipe"])

    def test_본문은_100자까지만_보여_줌(self):
        self.make_post(content="가" * 100, minutes=1)
        self.make_post(content="가" * 101, minutes=0)
        cards = self.get_feed().data["results"]
        self.assertEqual(cards[0]["content_preview"], "가" * 100)
        self.assertEqual(cards[1]["content_preview"], "가" * 100 + "…")

    def test_글이_없으면_빈_목록(self):
        response = self.get_feed()
        self.assertEqual(response.data, {"results": [], "next": None, "has_next": False})

    def test_최신순으로_10개씩_빠짐없이_이어짐(self):
        # 같은 시각에 쓴 글이 페이지 경계에 걸려도 빠지거나 겹치지 않아야 함
        expected = []
        for number in range(23):
            post = self.make_post(minutes=number // 6)
            expected.insert(0, post.post_id)

        found = []
        sizes = []
        cursor = None
        while True:
            params = {}
            if cursor is not None:
                params["cursor"] = cursor
            response = self.get_feed(**params)
            found.extend(self.get_ids(response))
            sizes.append(len(response.data["results"]))
            cursor = response.data["next"]
            self.assertEqual(response.data["has_next"], cursor is not None)
            if cursor is None:
                break

        self.assertEqual(sizes, [10, 10, 3])
        self.assertEqual(found, expected)

    def test_딱_10개면_다음이_없음(self):
        for number in range(10):
            self.make_post(minutes=number)
        response = self.get_feed()
        self.assertEqual(len(response.data["results"]), 10)
        self.assertIsNone(response.data["next"])

    def test_잘못된_커서는_404(self):
        self.assertEqual(self.get_feed(cursor="엉뚱한값").status_code, 404)

    def test_종류로_거름(self):
        brag = self.make_post(minutes=1)
        recipe = self.make_post(feed_type="recipe")
        self.assertEqual(self.get_ids(self.get_feed()), [brag.post_id, recipe.post_id])
        self.assertEqual(self.get_ids(self.get_feed(type="brag")), [brag.post_id])
        self.assertEqual(self.get_ids(self.get_feed(type="recipe")), [recipe.post_id])

    def test_모르는_종류와_범위는_400(self):
        response = self.get_feed(type="share")
        self.assertEqual(response.status_code, 400)
        self.assertIn("type", response.data["error"]["fields"])

        response = self.get_feed(scope="friends")
        self.assertEqual(response.status_code, 400)
        self.assertIn("scope", response.data["error"]["fields"])

    def test_삭제된_글과_나눔_글은_제외(self):
        self.make_post()
        Post.objects.update(is_deleted=True)
        Post.objects.create(author=self.user, board=Post.Board.SHARE, content="나눔")
        self.assertEqual(self.get_feed().data["results"], [])

    def test_비공개_계정의_글은_본인에게만(self):
        post = self.make_post(self.private)
        self.assertEqual(self.get_feed().data["results"], [])

        self.client.force_authenticate(user=self.private)
        self.assertEqual(self.get_ids(self.get_feed()), [post.post_id])

    def test_글_수가_늘어도_쿼리_수는_같음(self):
        for number in range(8):
            self.make_post(self.other, minutes=number, completion=self.make_completion(self.other))
        with self.assertNumQueries(3):  # 글, 사진, 뱃지 태그
            self.get_feed()

    def test_비회원은_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.get_feed().status_code, 401)


# 예시 데이터 명령 (seed_community)
class SeedCommunityTests(MediaTestCase):
    @classmethod
    def setUpTestData(cls):
        # fixture의 완료 기록이 가리키는 공공 레시피 (실제로는 loaddata recipes가 넣음)
        for recipe_id in [276, 292, 467, 608, 956, 1096]:
            Recipe.objects.create(
                recipe_id=recipe_id,
                source=Recipe.Source.PUBLIC,
                source_recipe_id=str(recipe_id),
                recipe_name=f"레시피 {recipe_id}",
                is_recommendable=True,
            )
        # 나눔 글의 지역과 레시피 공유 글의 재료 그룹 (실제로는 seed_reference가 넣음)
        for code, name in [("30200", "유성구"), ("30170", "서구"), ("11680", "강남구")]:
            Region.objects.create(region_code=code, sido_name="시도", sigungu_name=name)
        for name in ["계란", "대파", "당근", "소금", "식용유", "두부", "양파", "간장"]:
            IngredientGroup.objects.create(group_name=name, category="분류")
        for name in ["고춧가루", "마늘", "설탕", "참기름"]:
            IngredientGroup.objects.create(group_name=name, category="분류")

    def test_두_번_실행해도_글과_사진이_그대로(self):
        for _ in range(2):
            call_command("seed_community", stdout=StringIO())

        self.assertEqual(Post.objects.count(), 18)
        self.assertEqual(get_user_model().objects.count(), 4)
        self.assertEqual(Comment.objects.count(), 14)
        self.assertEqual(PostReaction.objects.count(), 35)
        self.assertEqual(ShareDetail.objects.count(), 6)
        self.assertEqual(Recipe.objects.filter(source=Recipe.Source.USER).count(), 2)
        _, files = default_storage.listdir("uploads/post/seed")
        self.assertEqual(len(files), PostImage.objects.values("image_path").distinct().count())
        for image in PostImage.objects.all():
            self.assertTrue(default_storage.exists(image.image_path), image.image_path)

    def test_예전_예시_사진은_지우고_새로_넣음(self):
        call_command("seed_community", stdout=StringIO())
        # 사진이 더 많던 예전 예시 데이터처럼 남는 행을 만듦
        old = PostImage.objects.create(
            post_id=9001, image_path="uploads/post/seed/99.png", sort_order=2
        )

        call_command("seed_community", stdout=StringIO())

        self.assertFalse(PostImage.objects.filter(image_id=old.image_id).exists())
        self.assertEqual(PostImage.objects.count(), 21)

    def test_직접_쓴_글과_사용자는_그대로(self):
        user = get_user_model().objects.create_user(
            email="mine@example.com", password="pass1234!", nickname="원래있던사람"
        )
        post = Post.objects.create(author=user, board=Post.Board.FEED, content="원래 글")

        call_command("seed_community", stdout=StringIO())

        post.refresh_from_db()
        self.assertEqual(post.content, "원래 글")
        self.assertEqual(post.author, user)
        self.assertEqual(Post.objects.count(), 19)

    def test_이메일을_주면_예시_나눔_글만_내_지역으로(self):
        gangnam = Region.objects.get(region_code="11680")
        user = get_user_model().objects.create_user(
            email="mine@example.com", password="pass1234!", nickname="나", region=gangnam
        )
        post = Post.objects.create(author=user, board=Post.Board.SHARE, content="원래 글")
        ShareDetail.objects.create(post=post, title="원래 글", share_type="give", region_id="30200")

        call_command("seed_community", email="mine@example.com", stdout=StringIO())

        self.assertEqual(ShareDetail.objects.filter(region=gangnam).count(), 5)
        self.assertEqual(ShareDetail.objects.get(post=post).region_id, "30200")

    def test_예시_사용자는_로그인할_수_없음(self):
        call_command("seed_community", stdout=StringIO())
        for user in get_user_model().objects.all():
            self.assertFalse(user.has_usable_password())

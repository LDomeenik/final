"""
좋아요(COM-08) 테스트입니다.
"""

from django.db import IntegrityError, transaction
from django.urls import reverse

from .models import Post, PostReaction
from .tests import CommunityTestBase


class ReactionTests(CommunityTestBase):
    def get_url(self, post):
        return reverse("post_reaction", args=[post.post_id])

    def test_누르면_현재_상태를_응답(self):
        post = self.make_post(self.other)
        PostReaction.objects.create(post=post, user=self.private)

        response = self.client.post(self.get_url(post))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"is_reacted": True, "reaction_cnt": 2})

    def test_여러_번_눌러도_한_번만(self):
        post = self.make_post(self.other)
        for _ in range(3):
            response = self.client.post(self.get_url(post))
            self.assertEqual(response.data, {"is_reacted": True, "reaction_cnt": 1})
        self.assertEqual(PostReaction.objects.count(), 1)

    def test_취소하면_내_것만_빠지고_또_취소해도_같음(self):
        post = self.make_post(self.other)
        PostReaction.objects.create(post=post, user=self.user)
        PostReaction.objects.create(post=post, user=self.other)
        for _ in range(2):
            response = self.client.delete(self.get_url(post))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, {"is_reacted": False, "reaction_cnt": 1})
        self.assertEqual(PostReaction.objects.get().user, self.other)

    def test_같은_사람의_반응이_두_번_저장되지_않음(self):
        post = self.make_post()
        PostReaction.objects.create(post=post, user=self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PostReaction.objects.create(post=post, user=self.user)

    def test_삭제된_글은_404_비공개_글은_403(self):
        deleted = self.make_post(self.other)
        Post.objects.filter(pk=deleted.pk).update(is_deleted=True)
        private = self.make_post(self.private)
        for method in [self.client.post, self.client.delete]:
            self.assertEqual(method(self.get_url(deleted)).status_code, 404)
            self.assertEqual(method(self.get_url(private)).status_code, 403)
        self.assertEqual(PostReaction.objects.count(), 0)

    def test_목록과_상세에_수와_내_반응이_보임(self):
        liked = self.make_post(self.other, minutes=2)
        not_liked = self.make_post(self.other, minutes=1)
        PostReaction.objects.create(post=liked, user=self.user)
        PostReaction.objects.create(post=liked, user=self.other)
        PostReaction.objects.create(post=not_liked, user=self.other)

        cards = self.client.get(reverse("feed_list")).data["results"]
        self.assertEqual((cards[0]["like_cnt"], cards[0]["is_liked"]), (2, True))
        self.assertEqual((cards[1]["like_cnt"], cards[1]["is_liked"]), (1, False))

        detail = self.client.get(reverse("post_detail", args=[liked.post_id])).data
        self.assertEqual((detail["reaction_cnt"], detail["is_reacted"]), (2, True))

    def test_비회원은_401(self):
        post = self.make_post()
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.post(self.get_url(post)).status_code, 401)

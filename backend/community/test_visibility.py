"""
비공개 계정의 피드 글을 승인된 팔로워에게만 보여 주는지 확인하는 테스트입니다. (COM-09)
"""

from django.urls import reverse

from accounts.models import Follow

from .tests import CommunityTestBase


class FollowerVisibilityTests(CommunityTestBase):
    def follow(self, following, status="accepted", follower=None):
        return Follow.objects.create(
            follower=follower or self.user, following=following, status=status
        )

    def get_ids(self, url, **params):
        response = self.client.get(url, params)
        self.assertEqual(response.status_code, 200)
        ids = []
        for card in response.data["results"]:
            ids.append(card["post_id"])
        return ids

    def test_승인된_팔로워에게만_피드와_상세가_보임(self):
        post = self.make_post(self.private)
        feed = reverse("feed_list")
        urls = [
            reverse("post_detail", args=[post.post_id]),
            reverse("comment_list", args=[post.post_id]),
        ]

        follow = self.follow(self.private, "requested")
        self.assertEqual(self.get_ids(feed), [])
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)

        follow.status = "accepted"
        follow.save()
        self.assertEqual(self.get_ids(feed), [post.post_id])
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200)

        follow.delete()
        self.assertEqual(self.get_ids(feed), [])

    def test_상대가_나를_팔로우한_것으로는_보이지_않음(self):
        self.make_post(self.private)
        self.follow(self.user, follower=self.private)
        self.assertEqual(self.get_ids(reverse("feed_list")), [])

    def test_팔로잉_범위는_승인된_상대의_글만(self):
        mine = self.make_post(self.user)
        followed = self.make_post(self.other, minutes=1)
        self.make_post(self.private, minutes=2)
        self.follow(self.other)
        self.follow(self.private, "requested")
        feed = reverse("feed_list")

        self.assertEqual(self.get_ids(feed, scope="following"), [followed.post_id])
        self.assertEqual(self.get_ids(feed, scope="all"), [followed.post_id, mine.post_id])
        self.assertEqual(self.get_ids(feed, scope="following", type="recipe"), [])

    def test_사용자_글_목록은_그_사람_글만_볼_수_있을_때만(self):
        post = self.make_post(self.private)
        self.make_post(self.other)
        url = reverse("user_post_list", args=[self.private.id])

        self.assertEqual(self.get_ids(url), [])
        self.follow(self.private)
        self.assertEqual(self.get_ids(url), [post.post_id])

    def test_없는_사용자의_글_목록은_404(self):
        response = self.client.get(reverse("user_post_list", args=[999999]))
        self.assertEqual(response.status_code, 404)

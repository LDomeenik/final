"""
팔로우(COM-09), 사용자 프로필(AUTH-05), 공개 여부 변경(AUTH-03) 테스트입니다.
"""

from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from scores.models import WeeklyScore
from scores.services import get_week_start

from .models import Follow, User


# 공통 준비: 나, 공개 이웃, 비공개 계정
class FollowTestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = cls.make_user("나")
        cls.other = cls.make_user("이웃")
        cls.private = cls.make_user("비공개", is_public=False)

    @classmethod
    def make_user(cls, nickname, **extra):
        count = User.objects.count()
        return User.objects.create_user(
            email=f"follow{count}@example.com", password="pass1234!", nickname=nickname, **extra
        )

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def make_follow(self, follower, following, status="accepted"):
        return Follow.objects.create(follower=follower, following=following, status=status)

    def call(self, method, name, *args, **params):
        return getattr(self.client, method)(reverse(name, args=args), params)

    def get_nicknames(self, response):
        names = []
        for row in response.data["results"]:
            names.append(row["nickname"])
        return names


class FollowTests(FollowTestBase):
    def test_공개_계정은_바로_팔로잉(self):
        response = self.call("post", "user_follow", self.other.id)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"follow_status": "accepted", "follower_cnt": 1})
        self.assertIsNotNone(Follow.objects.get().accepted_at)

    def test_비공개_계정은_요청됨이고_팔로워로_세지_않음(self):
        response = self.call("post", "user_follow", self.private.id)

        self.assertEqual(response.data, {"follow_status": "requested", "follower_cnt": 0})
        self.assertIsNone(Follow.objects.get().accepted_at)

    def test_여러_번_눌러도_한_행이고_상태도_그대로(self):
        self.make_follow(self.user, self.private)

        response = self.call("post", "user_follow", self.private.id)

        self.assertEqual(response.data["follow_status"], "accepted")
        self.assertEqual(Follow.objects.count(), 1)

    def test_언팔로우와_요청_취소는_여러_번_해도_같음(self):
        self.make_follow(self.user, self.other)
        for _ in range(2):
            response = self.call("delete", "user_follow", self.other.id)
            self.assertEqual(response.data, {"follow_status": "none", "follower_cnt": 0})

        self.make_follow(self.user, self.private, "requested")
        self.call("delete", "user_follow", self.private.id)
        self.assertEqual(Follow.objects.count(), 0)

    def test_나는_팔로우할_수_없음(self):
        self.assertEqual(self.call("post", "user_follow", self.user.id).status_code, 400)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_follow(self.user, self.user)

    def test_없거나_탈퇴한_사용자는_404(self):
        gone = self.make_user("탈퇴", is_active=False)
        self.assertEqual(self.call("post", "user_follow", 999999).status_code, 404)
        self.assertEqual(self.call("post", "user_follow", gone.id).status_code, 404)

    def test_비회원은_모든_API가_401(self):
        self.client.force_authenticate(user=None)
        calls = [
            ("get", "user_profile", [self.other.id]),
            ("post", "user_follow", [self.other.id]),
            ("get", "follower_list", [self.other.id]),
            ("get", "following_list", [self.other.id]),
            ("delete", "my_follower", [self.other.id]),
            ("get", "follow_request_list", []),
            ("post", "follow_request_accept", [self.other.id]),
            ("post", "follow_request_reject", [self.other.id]),
        ]
        for method, name, args in calls:
            with self.subTest(name=name):
                self.assertEqual(self.call(method, name, *args).status_code, 401)


class FollowRequestTests(FollowTestBase):
    def setUp(self):
        self.client.force_authenticate(user=self.private)

    def test_받은_요청만_보임(self):
        self.make_follow(self.user, self.private, "requested")
        self.make_follow(self.other, self.private)
        self.make_follow(self.private, self.other)

        response = self.call("get", "follow_request_list")

        self.assertEqual(self.get_nicknames(response), ["나"])
        self.assertIn("requested_at", response.data["results"][0])
        self.assertEqual(self.call("get", "me").data["pending_follow_request_cnt"], 1)

    def test_승인하면_팔로워가_됨(self):
        self.make_follow(self.user, self.private, "requested")

        response = self.call("post", "follow_request_accept", self.user.id)

        self.assertEqual(response.data, {"follower_cnt": 1})
        follow = Follow.objects.get()
        self.assertEqual(follow.status, "accepted")
        self.assertIsNotNone(follow.accepted_at)

    def test_거절하면_행이_지워지고_다시_요청할_수_있음(self):
        self.make_follow(self.user, self.private, "requested")

        self.assertEqual(self.call("post", "follow_request_reject", self.user.id).status_code, 204)
        self.assertEqual(Follow.objects.count(), 0)

        self.client.force_authenticate(user=self.user)
        response = self.call("post", "user_follow", self.private.id)
        self.assertEqual(response.data["follow_status"], "requested")

    def test_없는_요청과_남이_받은_요청은_404(self):
        follow = self.make_follow(self.user, self.private, "requested")
        for name in ["follow_request_accept", "follow_request_reject"]:
            self.assertEqual(self.call("post", name, self.other.id).status_code, 404)

            self.client.force_authenticate(user=self.other)
            self.assertEqual(self.call("post", name, self.user.id).status_code, 404)
            self.client.force_authenticate(user=self.private)

        follow.refresh_from_db()
        self.assertEqual(follow.status, "requested")

    def test_이미_팔로워면_거절로_지울_수_없음(self):
        self.make_follow(self.user, self.private)
        self.assertEqual(self.call("post", "follow_request_reject", self.user.id).status_code, 404)
        self.assertEqual(Follow.objects.count(), 1)

    def test_팔로워_삭제는_내_팔로워만(self):
        self.make_follow(self.user, self.private)
        self.make_follow(self.user, self.other)
        self.make_follow(self.private, self.user)

        response = self.call("delete", "my_follower", self.user.id)

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Follow.objects.filter(following=self.private).exists())
        self.assertEqual(Follow.objects.count(), 2)


class FollowListTests(FollowTestBase):
    def test_승인된_팔로워만_보고_상태는_보는_사람_기준(self):
        third = self.make_user("셋째")
        gone = self.make_user("탈퇴", is_active=False)
        self.make_follow(self.user, self.other)
        self.make_follow(third, self.other)
        self.make_follow(gone, self.other)
        self.make_follow(self.private, self.other, "requested")
        self.make_follow(self.user, third)

        response = self.call("get", "follower_list", self.other.id)

        self.assertEqual(self.get_nicknames(response), ["셋째", "나"])
        rows = response.data["results"]
        self.assertEqual(rows[0]["follow_status"], "accepted")
        self.assertFalse(rows[0]["is_me"])
        self.assertEqual(rows[1]["follow_status"], "none")
        self.assertTrue(rows[1]["is_me"])

        response = self.call("get", "following_list", self.user.id)
        self.assertEqual(self.get_nicknames(response), ["셋째", "이웃"])

    def test_비공개_계정의_목록은_승인된_팔로워와_본인만(self):
        for name in ["follower_list", "following_list"]:
            self.assertEqual(self.call("get", name, self.private.id).status_code, 403)

        follow = self.make_follow(self.user, self.private, "requested")
        self.assertEqual(self.call("get", "follower_list", self.private.id).status_code, 403)

        follow.status = "accepted"
        follow.save()
        self.assertEqual(self.call("get", "follower_list", self.private.id).status_code, 200)

        self.client.force_authenticate(user=self.private)
        self.assertEqual(self.call("get", "follower_list", self.private.id).status_code, 200)

    def test_20명씩_나누고_쿼리_수는_인원과_상관없음(self):
        for number in range(21):
            self.make_follow(self.make_user(f"팔로워{number}"), self.other)

        with self.assertNumQueries(2):
            response = self.call("get", "follower_list", self.other.id)

        self.assertEqual(len(response.data["results"]), 20)
        self.assertTrue(response.data["has_next"])
        response = self.call("get", "follower_list", self.other.id, cursor=response.data["next"])
        self.assertEqual(len(response.data["results"]), 1)
        self.assertFalse(response.data["has_next"])


class ProfileTests(FollowTestBase):
    def test_공개_프로필(self):
        self.make_follow(self.user, self.other)
        WeeklyScore.objects.create(
            user=self.other, week_start=get_week_start(timezone.localdate()), current_score=63
        )

        data = self.call("get", "user_profile", self.other.id).data

        self.assertEqual(data["nickname"], "이웃")
        self.assertTrue(data["can_view"])
        self.assertEqual(data["this_week_score"], 63)
        self.assertEqual(data["follower_cnt"], 1)
        self.assertEqual(data["follow_status"], "accepted")
        self.assertFalse(data["is_me"])
        self.assertNotIn("email", data)

    def test_비공개_프로필은_승인_전까지_점수를_숨김(self):
        follow = self.make_follow(self.user, self.private, "requested")
        data = self.call("get", "user_profile", self.private.id).data
        self.assertFalse(data["can_view"])
        self.assertIsNone(data["this_week_score"])
        self.assertEqual(data["follow_status"], "requested")

        follow.status = "accepted"
        follow.save()
        data = self.call("get", "user_profile", self.private.id).data
        self.assertTrue(data["can_view"])
        self.assertEqual(data["this_week_score"], 50)

    def test_탈퇴한_사용자(self):
        gone = self.make_user("탈퇴", is_active=False)
        data = self.call("get", "user_profile", gone.id).data
        self.assertTrue(data["is_withdrawn"])
        self.assertFalse(data["can_view"])

    def test_없는_사용자는_404(self):
        self.assertEqual(self.call("get", "user_profile", 999999).status_code, 404)


class VisibilityTests(FollowTestBase):
    def change(self, **data):
        return self.client.patch(reverse("me"), data, format="json")

    def test_공개로_바꾸면_대기_중인_요청을_모두_승인(self):
        self.make_follow(self.user, self.private, "requested")
        self.make_follow(self.other, self.private, "requested")
        elsewhere = self.make_follow(self.private, self.other, "requested")
        self.client.force_authenticate(user=self.private)

        response = self.change(is_public=True)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_public"])
        self.assertEqual(response.data["auto_accepted_cnt"], 2)
        self.assertEqual(response.data["pending_follow_request_cnt"], 0)
        elsewhere.refresh_from_db()
        self.assertEqual(elsewhere.status, "requested")

    def test_비공개로_바꾸면_팔로워는_그대로(self):
        self.make_follow(self.other, self.user)

        response = self.change(is_public=False)

        self.assertEqual(response.data["auto_accepted_cnt"], 0)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_public)
        self.assertEqual(Follow.objects.get().status, "accepted")

    def test_값이_없거나_틀리면_400(self):
        self.assertEqual(self.change().status_code, 400)
        self.assertEqual(self.change(is_public="아마도").status_code, 400)

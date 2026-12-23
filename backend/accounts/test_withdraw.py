"""
회원 탈퇴(AUTH-04) 테스트입니다.
"""

from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.files.storage import InMemoryStorage
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from community.models import Comment, Post, ShareDetail
from notifications.models import Notification
from notifications.services import create_notification

from .email_services import make_email_token
from .models import Region, User


class WithdrawTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.region = Region.objects.create(
            region_code="99998", sido_name="시험시", sigungu_name="시험구"
        )
        cls.user = User.objects.create_user(
            email="leave@example.com",
            password="before1234!",
            nickname="떠나는이",
            bio="안녕하세요",
            region=cls.region,
            household_size=2,
            preferred_cuisines=["밥"],
        )
        cls.other = User.objects.create_user(
            email="stay@example.com", password="before1234!", nickname="남는이"
        )

    def setUp(self):
        self.user.refresh_from_db()
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def withdraw(self, password="before1234!"):
        # 파일 삭제는 DB 저장이 확정된 뒤에 실행되므로, 테스트에서도 실행되게 함
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse("withdraw"), {"password": password}, format="json")

    def login(self, email):
        data = {"email": email, "password": "before1234!"}
        return APIClient().post(reverse("login"), data, format="json")

    def create_share(self, author, trade_status):
        post = Post.objects.create(author=author, board=Post.Board.SHARE, content="나눔")
        ShareDetail.objects.create(
            post=post,
            title="두부",
            share_type=ShareDetail.ShareType.GIVE,
            region=self.region,
            trade_status=trade_status,
        )
        return post

    def assert_not_withdrawn(self):
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertEqual(self.user.nickname, "떠나는이")

    def test_탈퇴하면_계정은_남고_개인정보는_비움(self):
        self.assertEqual(self.withdraw().status_code, 204)

        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertIsNotNone(self.user.withdrawn_at)
        self.assertEqual(self.user.nickname, f"탈퇴한 사용자#{self.user.id}")
        self.assertIsNone(self.user.email)
        self.assertFalse(self.user.has_usable_password())
        self.assertEqual(self.user.bio, "")
        self.assertIsNone(self.user.region)
        self.assertIsNone(self.user.household_size)
        self.assertEqual(self.user.preferred_cuisines, [])

    def test_탈퇴하면_로그인과_기존_토큰_모두_사용_불가(self):
        tokens = self.login("leave@example.com").data
        self.assertEqual(self.withdraw().status_code, 204)

        self.assertEqual(self.login("leave@example.com").status_code, 401)
        response = APIClient().post(
            reverse("token_refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(response.status_code, 401)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(client.get(reverse("me")).status_code, 401)

    def test_비밀번호가_틀리면_그대로(self):
        response = self.withdraw("wrong1234!")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(list(response.data["error"]["fields"]), ["password"])
        self.assert_not_withdrawn()

    def test_진행_중인_내_나눔_글만_삭제(self):
        open_post = self.create_share(self.user, ShareDetail.TradeStatus.OPEN)
        reserved = self.create_share(self.user, ShareDetail.TradeStatus.RESERVED)
        done = self.create_share(self.user, ShareDetail.TradeStatus.DONE)
        others = self.create_share(self.other, ShareDetail.TradeStatus.OPEN)
        feed = Post.objects.create(author=self.user, board=Post.Board.FEED, content="자랑")
        comment = Comment.objects.create(post=others, author=self.user, content="댓글")

        self.assertEqual(self.withdraw().status_code, 204)

        for post, is_deleted in [
            (open_post, True),
            (reserved, True),
            (done, False),
            (others, False),
            (feed, False),
        ]:
            post.refresh_from_db()
            self.assertEqual(post.is_deleted, is_deleted)
        comment.refresh_from_db()
        self.assertFalse(comment.is_deleted)

    def test_내가_보낸_알림만_삭제(self):
        notif_type = Notification.NotifType.FOLLOW
        create_notification(self.other, notif_type, "떠나는이님이 나를 팔로우해요", actor=self.user)
        create_notification(self.user, notif_type, "남는이님이 나를 팔로우해요", actor=self.other)

        self.assertEqual(self.withdraw().status_code, 204)

        self.assertFalse(Notification.objects.filter(actor=self.user).exists())
        self.assertTrue(Notification.objects.filter(actor=self.other).exists())

    def test_프로필_사진_파일도_삭제(self):
        storage = InMemoryStorage()
        path = storage.save("uploads/profile/test.png", ContentFile(b"image"))
        self.user.profile_image_path = path
        self.user.save()

        with patch("accounts.services.default_storage", storage):
            self.assertEqual(self.withdraw().status_code, 204)

        self.user.refresh_from_db()
        self.assertEqual(self.user.profile_image_path, "")
        self.assertFalse(storage.exists(path))

    def test_중간에_실패하면_모두_되돌림(self):
        share = self.create_share(self.user, ShareDetail.TradeStatus.OPEN)
        self.client.raise_request_exception = False

        with patch("accounts.services.blacklist_all_tokens", side_effect=RuntimeError):
            self.assertEqual(self.withdraw().status_code, 500)

        self.assert_not_withdrawn()
        share.refresh_from_db()
        self.assertFalse(share.is_deleted)

    def test_탈퇴한_이메일과_닉네임으로_다시_가입(self):
        self.assertEqual(self.withdraw().status_code, 204)

        data = {
            "email": "leave@example.com",
            "email_token": make_email_token("leave@example.com"),
            "password": "before1234!",
            "password_confirm": "before1234!",
            "nickname": "떠나는이",
        }
        self.assertEqual(APIClient().post(reverse("signup"), data, format="json").status_code, 201)

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.withdraw().status_code, 401)

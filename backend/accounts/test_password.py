"""
비밀번호 변경(AUTH-03) 테스트입니다.
"""

from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from .models import User


class PasswordChangeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="password@example.com", password="before1234!", nickname="비번이"
        )
        cls.other = User.objects.create_user(
            email="password-other@example.com", password="before1234!", nickname="이웃"
        )

    def setUp(self):
        self.user.refresh_from_db()
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def change(self, current="before1234!", new="after5678!", confirm="after5678!"):
        data = {
            "current_password": current,
            "new_password": new,
            "new_password_confirm": confirm,
        }
        return self.client.post(reverse("change_password"), data, format="json")

    def login(self, email, password):
        data = {"email": email, "password": password}
        return APIClient().post(reverse("login"), data, format="json")

    def refresh(self, token):
        return APIClient().post(reverse("token_refresh"), {"refresh": token}, format="json")

    def assert_rejected(self, response, field):
        self.assertEqual(response.status_code, 400)
        self.assertEqual(list(response.data["error"]["fields"]), [field])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("before1234!"))

    def test_바꾸면_새_비밀번호로만_로그인(self):
        response = self.change()

        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.login(self.user.email, "after5678!").status_code, 200)
        self.assertEqual(self.login(self.user.email, "before1234!").status_code, 401)

    def test_바꾸면_내_모든_refresh만_무효(self):
        first = self.login(self.user.email, "before1234!").data["refresh"]
        second = self.login(self.user.email, "before1234!").data["refresh"]
        others = self.login(self.other.email, "before1234!").data["refresh"]
        # 이미 로그아웃한 기기가 있어도 오류 없이 처리
        APIClient().post(reverse("logout"), {"refresh": first}, format="json")

        self.assertEqual(self.change().status_code, 204)

        self.assertEqual(self.refresh(first).status_code, 401)
        self.assertEqual(self.refresh(second).status_code, 401)
        self.assertEqual(self.refresh(others).status_code, 200)

    def test_실패하면_로그인_상태_유지(self):
        token = self.login(self.user.email, "before1234!").data["refresh"]

        self.assert_rejected(self.change(current="wrong1234!"), "current_password")
        self.assertEqual(self.refresh(token).status_code, 200)

    def test_새_비밀번호_확인_불일치(self):
        self.assert_rejected(self.change(confirm="after9999!"), "new_password_confirm")

    def test_약한_비밀번호(self):
        self.assert_rejected(self.change(new="12345678", confirm="12345678"), "new_password")

    def test_이메일과_비슷한_비밀번호(self):
        email = self.user.email
        self.assert_rejected(self.change(new=email, confirm=email), "new_password")

    def test_빈_값(self):
        self.assert_rejected(self.change(current=""), "current_password")

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.change().status_code, 401)

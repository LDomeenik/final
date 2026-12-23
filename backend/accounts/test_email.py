"""
이메일 인증(AUTH-01)과 비밀번호 찾기(AUTH-07) 테스트입니다.
메일은 실제로 보내지 않고 mail.outbox에 쌓입니다.
"""

import re
from datetime import timedelta
from smtplib import SMTPAuthenticationError
from unittest import mock

import time_machine
from django.core import mail
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import EmailVerification, SocialAccount, User

EMAIL = "New@example.com"


class EmailVerificationTests(APITestCase):
    def setUp(self):
        cache.clear()  # IP별 요청 횟수 초기화

    def send(self, email=EMAIL):
        return self.client.post("/api/v1/auth/email/send-code/", {"email": email}, format="json")

    def verify(self, code, email=EMAIL):
        return self.client.post(
            "/api/v1/auth/email/verify-code/", {"email": email, "code": code}, format="json"
        )

    def signup(self, token, email=EMAIL):
        data = {
            "email": email,
            "email_token": token,
            "password": "fridge1234!",
            "password_confirm": "fridge1234!",
            "nickname": "새내기",
        }
        return self.client.post("/api/v1/auth/signup/", data, format="json")

    # 마지막으로 보낸 메일의 번호
    def sent_code(self):
        return re.search(r"\d{6}", mail.outbox[-1].body).group()

    def wrong_code(self):
        return "000000" if self.sent_code() != "000000" else "111111"

    def later(self, **kwargs):
        return time_machine.travel(timezone.now() + timedelta(**kwargs))

    def test_번호를_받아_확인하고_가입(self):
        response = self.send()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"expires_in": 300, "resend_after": 60, "is_console": False}
        )
        self.assertEqual(mail.outbox[0].to, ["new@example.com"])
        self.assertNotIn(self.sent_code(), EmailVerification.objects.get().code_hash)

        token = self.verify(self.sent_code()).json()["email_token"]
        self.assertEqual(self.signup(token).status_code, 201)
        self.assertTrue(User.objects.filter(email__iexact=EMAIL).exists())

    def test_인증하지_않으면_가입할_수_없음(self):
        self.send()
        token = self.verify(self.sent_code()).json()["email_token"]
        for bad_token, email in (("", EMAIL), ("x", EMAIL), (token, "other@example.com")):
            with self.subTest(email=email, token=bad_token[:5]):
                response = self.signup(bad_token, email)
                self.assertEqual(response.status_code, 400)
                self.assertIn("email", response.json()["error"]["fields"])
        with self.later(minutes=31):
            self.assertEqual(self.signup(token).status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_번호는_한_번만_쓸_수_있음(self):
        self.send()
        code = self.sent_code()
        self.assertEqual(self.verify(code).status_code, 200)
        self.assertEqual(self.verify(code).status_code, 400)

    def test_5분이_지나면_만료(self):
        self.send()
        with self.later(minutes=5, seconds=1):
            response = self.verify(self.sent_code())
        self.assertEqual(response.status_code, 400)
        self.assertIn("만료", response.json()["error"]["fields"]["code"][0])

    def test_5번_틀리면_맞는_번호도_안_됨(self):
        self.send()
        for _ in range(5):
            self.assertIn("맞지 않아요", self.verify(self.wrong_code()).content.decode())
        self.assertIn("여러 번", self.verify(self.sent_code()).content.decode())

        # 다시 받으면 새 번호로 확인할 수 있음
        with self.later(minutes=1, seconds=1):
            self.send()
            self.assertEqual(self.verify(self.sent_code()).status_code, 200)

    def test_다시_받으면_이전_번호는_못_씀(self):
        self.send()
        EmailVerification.objects.update(sent_at=timezone.now() - timedelta(minutes=2))
        old_code = self.sent_code()
        with mock.patch("accounts.email_services.secrets.randbelow", return_value=7):
            self.send()
        self.assertEqual(self.sent_code(), "000007")
        if old_code != "000007":
            self.assertEqual(self.verify(old_code).status_code, 400)
        self.assertEqual(self.verify("000007").status_code, 200)

    def test_1분_안에_다시_보내면_429(self):
        self.send()
        response = self.send(EMAIL.lower())
        self.assertEqual(response.status_code, 429)
        self.assertIn("1분", response.json()["error"]["message"])
        self.assertEqual(len(mail.outbox), 1)

    def test_이미_가입한_이메일과_잘못된_형식은_보내지_않음(self):
        User.objects.create_user("new@example.com", "x", nickname="기존")
        self.assertEqual(self.send().status_code, 400)
        self.assertEqual(self.send("abc").status_code, 400)
        self.assertEqual(mail.outbox, [])

    # 실패하면 기록을 지워서 1분을 기다리지 않고 다시 시도할 수 있음
    def test_메일을_보내지_못하면_502(self):
        for error in (SMTPAuthenticationError(535, b"bad"), TimeoutError()):
            with mock.patch("accounts.email_services.send_mail", side_effect=error):
                self.assertEqual(self.send().status_code, 502)
        self.assertEqual(self.send().status_code, 200)

    def test_한_곳에서_너무_많이_보내면_429(self):
        for number in range(20):
            self.assertEqual(self.send(f"a{number}@example.com").status_code, 200)
        self.assertEqual(self.send("last@example.com").status_code, 429)


class PasswordResetTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("me@example.com", "before1234!", nickname="건망증")

    def post(self, path, **data):
        return self.client.post(f"/api/v1/auth/{path}/", data, format="json")

    # 인증번호를 받아 확인까지 마친 토큰
    def get_token(self, email="ME@example.com"):
        self.assertEqual(self.post("password-reset/send-code", email=email).status_code, 200)
        code = re.search(r"\d{6}", mail.outbox[-1].body).group()
        return self.post("email/verify-code", email=email, code=code).json()["email_token"]

    def reset(self, token, email="me@example.com", password="after5678!", confirm=None):
        return self.post(
            "password-reset",
            email=email,
            email_token=token,
            new_password=password,
            new_password_confirm=confirm or password,
        )

    def test_인증하고_새_비밀번호로_로그인(self):
        old = self.post("login", email="me@example.com", password="before1234!").json()
        token = self.get_token()
        self.assertIn("비밀번호 찾기 인증번호", mail.outbox[-1].body)

        self.assertEqual(self.reset(token).status_code, 204)
        login = self.post("login", email="me@example.com", password="after5678!")
        self.assertEqual(login.status_code, 200)
        login = self.post("login", email="me@example.com", password="before1234!")
        self.assertEqual(login.status_code, 401)
        # 로그인해 둔 다른 기기는 로그아웃
        self.assertEqual(self.post("token/refresh", refresh=old["refresh"]).status_code, 401)

    def test_가입하지_않았거나_막힌_계정에는_보내지_않음(self):
        blocked = User.objects.create_user("no@example.com", "x", nickname="막힘", is_active=False)
        social = User.objects.create(email=None, nickname="소셜")
        SocialAccount.objects.create(user=social, provider="kakao", provider_uid="1")
        for email in ("nobody@example.com", blocked.email):
            response = self.post("password-reset/send-code", email=email)
            self.assertEqual(response.status_code, 400)
            self.assertIn("소셜 로그인", response.json()["error"]["fields"]["email"][0])
        self.assertEqual(mail.outbox, [])

    def test_인증하지_않은_이메일은_바꿀_수_없음(self):
        User.objects.create_user("other@example.com", "other1234!", nickname="남")
        token = self.get_token()
        for bad_token, email in (("x", "me@example.com"), (token, "other@example.com")):
            response = self.reset(bad_token, email)
            self.assertEqual(response.status_code, 400)
            self.assertIn("email", response.json()["error"]["fields"])
        with time_machine.travel(timezone.now() + timedelta(minutes=31)):
            self.assertEqual(self.reset(token).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("before1234!"))

    def test_비밀번호_규칙과_확인(self):
        token = self.get_token()
        fields = self.reset(token, password="12345678").json()["error"]["fields"]
        self.assertIn("new_password", fields)
        fields = self.reset(token, confirm="different1!").json()["error"]["fields"]
        self.assertIn("new_password_confirm", fields)
        self.assertEqual(self.reset(token).status_code, 204)  # 고쳐서 다시 보내면 성공

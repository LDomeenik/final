"""
회원가입 이메일 인증(AUTH-01) 테스트입니다. 메일은 실제로 보내지 않고 mail.outbox에 쌓입니다.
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

from .models import EmailVerification, User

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

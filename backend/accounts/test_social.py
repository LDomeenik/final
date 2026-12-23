"""
소셜 로그인(AUTH-06) 테스트입니다. 외부 서비스 호출은 가짜로 바꿉니다.
"""

import io
import json
from datetime import timedelta
from unittest import mock
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import time_machine
from django.core import signing
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Region, SocialAccount, User

KEYS = {
    "google": ("g-id", "g-secret"),
    "kakao": ("k-id", "k-secret"),
    "naver": ("n-id", "n-secret"),
}
PROFILES = {
    "google": {"sub": "123"},
    "kakao": {"id": 123},  # 카카오 회원번호는 숫자로 옴
    "naver": {"resultcode": "00", "response": {"id": "123"}},
}


@override_settings(
    SOCIAL_LOGIN_KEYS=KEYS,
    FRONTEND_URL="http://localhost:5173",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.dummy.DummyCache"}},
)
class SocialLoginTests(APITestCase):
    # 외부 서비스의 응답을 정해 두고 로그인 (responses: 토큰 응답, 회원 조회 응답)
    def login(self, provider="kakao", responses=None):
        if responses is None:
            responses = [{"access_token": "tok"}, PROFILES[provider]]
        with mock.patch("accounts.social_clients.urlopen") as self.urlopen:
            self.urlopen.return_value.__enter__.side_effect = [
                io.BytesIO(json.dumps(row).encode()) for row in responses
            ]
            return self.client.post(
                f"/api/v1/auth/social/{provider}/", {"code": "c1", "state": "s1"}, format="json"
            )

    def signup(self, token, nickname="새내기", **extra):
        return self.client.post(
            "/api/v1/auth/social/signup/",
            {"signup_token": token, "nickname": nickname, **extra},
            format="json",
        )

    def join(self, provider="kakao", **extra):
        response = self.signup(self.login(provider).json()["signup_token"], **extra)
        self.assertEqual(response.status_code, 201, response.content)
        return User.objects.get(id=response.json()["user"]["id"])

    def test_로그인_화면_주소(self):
        rows = self.client.get("/api/v1/auth/social/").json()["results"]
        self.assertEqual([row["provider"] for row in rows], ["google", "kakao", "naver"])
        params = parse_qs(urlsplit(rows[0]["authorize_url"]).query)
        self.assertEqual(params["client_id"], ["g-id"])
        self.assertEqual(params["redirect_uri"], ["http://localhost:5173/auth/google"])
        self.assertEqual(params["scope"], ["openid"])
        self.assertNotIn("secret", json.dumps(rows))

    @override_settings(SOCIAL_LOGIN_KEYS={**KEYS, "google": ("g-id", ""), "naver": ("", "")})
    def test_키가_없는_서비스는_숨기고_막음(self):
        rows = self.client.get("/api/v1/auth/social/").json()["results"]
        self.assertEqual([row["provider"] for row in rows], ["kakao"])
        self.assertEqual(self.login("google").status_code, 404)
        self.assertEqual(self.login("facebook", []).status_code, 404)

    def test_처음이면_가입하고_다음부터는_바로_로그인(self):
        Region.objects.create(region_code="30200", sido_name="대전광역시", sigungu_name="유성구")
        for provider in KEYS:
            with self.subTest(provider):
                first = self.login(provider).json()
                self.assertTrue(first["is_new"])
                self.assertNotIn("access", first)

                response = self.signup(first["signup_token"], provider, region_code="30200")
                self.assertEqual(response.status_code, 201)
                user = response.json()["user"]
                self.assertEqual((user["email"], user["has_password"]), (None, False))
                self.assertEqual(user["region"]["region_code"], "30200")

                again = self.login(provider).json()
                self.assertFalse(again["is_new"])
                self.assertEqual(again["user"]["id"], user["id"])
                self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {again['access']}")
                self.assertEqual(self.client.get("/api/v1/users/me/").status_code, 200)
                self.client.credentials()
        # 회원번호가 같아도 서비스가 다르면 다른 사람
        self.assertEqual(User.objects.count(), 3)

    def test_가구_인원과_선호_요리도_골라서_가입(self):
        user = self.join(household_size=2, preferred_cuisines=["밥", "반찬"])
        self.assertEqual((user.household_size, user.preferred_cuisines), (2, ["밥", "반찬"]))

        # 고르지 않아도 가입 (화면은 null과 빈 목록을 보냄)
        user = self.join("naver", nickname="둘째", household_size=None, preferred_cuisines=[])
        self.assertEqual((user.household_size, user.preferred_cuisines), (None, []))

        token = self.login("google").json()["signup_token"]
        for extra in ({"household_size": 11}, {"preferred_cuisines": ["분식"]}):
            self.assertEqual(self.signup(token, "셋째", **extra).status_code, 400)

    def test_토큰_요청에_보내는_값(self):
        self.login("naver")
        token_request, profile_request = [call.args[0] for call in self.urlopen.call_args_list]
        form = parse_qs(token_request.data.decode())
        self.assertEqual(form["client_secret"], ["n-secret"])
        self.assertEqual((form["code"], form["state"]), (["c1"], ["s1"]))
        self.assertEqual(form["redirect_uri"], ["http://localhost:5173/auth/naver"])
        self.assertEqual(profile_request.get_header("Authorization"), "Bearer tok")

    # 네이버는 코드가 틀려도 200으로 오류를 돌려줌
    def test_외부_서비스가_실패하면_502(self):
        for responses in (
            [{"error": "invalid_request"}],
            [{"access_token": "tok"}, {"response": None}],
            [{"access_token": "tok"}, []],
        ):
            with self.subTest(responses):
                response = self.login("naver", responses)
                self.assertEqual(response.status_code, 502)
        error = HTTPError("https://x", 400, "bad", {}, None)
        with mock.patch("accounts.social_clients.urlopen", side_effect=error):
            response = self.client.post(
                "/api/v1/auth/social/kakao/", {"code": "c", "state": "s"}, format="json"
            )
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["code"], "external_api_error")

    def test_가입_토큰을_바꾸거나_시간이_지나면_409(self):
        token = self.login().json()["signup_token"]
        self.assertEqual(self.signup(token + "x").status_code, 409)
        forged = signing.dumps({"provider": "kakao", "uid": "999"}, salt="other")
        self.assertEqual(self.signup(forged).status_code, 409)
        with time_machine.travel(timezone.now() + timedelta(minutes=11)):
            self.assertEqual(self.signup(token).status_code, 409)
        self.assertFalse(User.objects.exists())

    def test_같은_토큰으로_두_번_가입하면_409(self):
        token = self.login().json()["signup_token"]
        self.signup(token)
        self.assertEqual(self.signup(token, "다른이름").status_code, 409)
        self.assertEqual(User.objects.count(), 1)

    def test_닉네임이_중복이면_400이고_같은_토큰으로_다시_가입(self):
        User.objects.create_user("a@example.com", "pass1234!", nickname="새내기")
        token = self.login().json()["signup_token"]
        response = self.signup(token)
        self.assertEqual(response.status_code, 400)
        self.assertIn("nickname", response.json()["error"]["fields"])
        self.assertEqual(self.signup(token, "새내기2").status_code, 201)

    def test_비밀번호로는_로그인할_수_없음(self):
        user = self.join()
        self.assertFalse(user.has_usable_password())
        for email in ("", "None", "새내기"):
            response = self.client.post(
                "/api/v1/auth/login/", {"email": email, "password": "x"}, format="json"
            )
            self.assertIn(response.status_code, (400, 401))

    def test_탈퇴는_비밀번호_없이_하고_다시_가입할_수_있음(self):
        user = self.join()
        self.client.force_authenticate(user)
        self.assertEqual(self.client.post("/api/v1/users/me/withdraw/").status_code, 204)
        self.client.force_authenticate(None)
        self.assertFalse(SocialAccount.objects.exists())
        self.assertNotEqual(self.join(nickname="돌아온이").id, user.id)

    def test_이메일_계정은_비밀번호_없이_탈퇴할_수_없음(self):
        user = User.objects.create_user("a@example.com", "pass1234!", nickname="이메일회원")
        self.client.force_authenticate(user)
        response = self.client.post("/api/v1/users/me/withdraw/")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(self.client.get("/api/v1/users/me/").json()["has_password"])

    def test_관리자가_막은_계정은_로그인할_수_없음(self):
        User.objects.filter(id=self.join().id).update(is_active=False)
        self.assertEqual(self.login().status_code, 403)

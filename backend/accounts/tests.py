from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from .email_services import make_email_token
from .models import Region, User


# 시·군·구 목록
class RegionListTests(APITestCase):
    def setUp(self):
        Region.objects.create(region_code="30200", sido_name="대전광역시", sigungu_name="유성구")
        Region.objects.create(region_code="30110", sido_name="대전광역시", sigungu_name="동구")
        Region.objects.create(
            region_code="51110",
            sido_name="강원특별자치도",
            sigungu_name="춘천시",
        )
        Region.objects.create(
            region_code="99999",
            sido_name="대전광역시",
            sigungu_name="폐지구",
            is_active=False,
        )

    def test_시도별로_묶어서_가나다순으로_반환(self):
        response = self.client.get(reverse("region_list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["results"]
        self.assertEqual(results[0]["sido_name"], "강원특별자치도")
        self.assertEqual(results[1]["sido_name"], "대전광역시")

        daejeon_names = []
        for sigungu in results[1]["sigungu"]:
            daejeon_names.append(sigungu["sigungu_name"])
        self.assertEqual(daejeon_names, ["동구", "유성구"])

    def test_사용하지_않는_지역은_빠짐(self):
        response = self.client.get(reverse("region_list"))

        self.assertNotIn("폐지구", response.content.decode())


# 이메일·닉네임 중복 확인
class CheckDuplicateTests(APITestCase):
    def setUp(self):
        User.objects.create_user(email="taken@example.com", password="x", nickname="dang")

    def test_이메일_형식_오류(self):
        response = self.client.get(reverse("check_email"), {"email": "abc"})

        self.assertFalse(response.data["available"])

    def test_이메일_대소문자만_달라도_사용_중(self):
        response = self.client.get(reverse("check_email"), {"email": " TAKEN@example.com "})

        self.assertFalse(response.data["available"])
        self.assertEqual(response.data["message"], "이미 사용 중인 이메일이에요.")

    def test_새_이메일은_사용_가능(self):
        response = self.client.get(reverse("check_email"), {"email": "new@example.com"})

        self.assertTrue(response.data["available"])

    def test_닉네임_길이_오류(self):
        response = self.client.get(reverse("check_nickname"), {"nickname": "a"})
        self.assertFalse(response.data["available"])

        response = self.client.get(reverse("check_nickname"), {"nickname": "a" * 21})
        self.assertFalse(response.data["available"])

    def test_닉네임_대소문자만_달라도_사용_중(self):
        response = self.client.get(reverse("check_nickname"), {"nickname": "DANG"})

        self.assertFalse(response.data["available"])

    def test_새_닉네임은_사용_가능(self):
        response = self.client.get(reverse("check_nickname"), {"nickname": "냉장고"})

        self.assertTrue(response.data["available"])


# 회원가입
class SignupTests(APITestCase):
    def setUp(self):
        Region.objects.create(region_code="30200", sido_name="대전광역시", sigungu_name="유성구")
        Region.objects.create(
            region_code="99999",
            sido_name="대전광역시",
            sigungu_name="폐지구",
            is_active=False,
        )
        self.url = reverse("signup")
        self.data = {
            "email": "jongyun@example.com",
            "email_token": make_email_token("jongyun@example.com"),
            "password": "fridge1234!",
            "password_confirm": "fridge1234!",
            "nickname": "냉장고지킴이",
            "region_code": "30200",
            "household_size": 1,
            "preferred_cuisines": ["국&찌개", "반찬"],
        }

    def test_가입_성공(self):
        response = self.client.post(self.url, self.data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(email="jongyun@example.com")
        self.assertTrue(user.check_password("fridge1234!"))
        self.assertEqual(user.preferred_cuisines, ["국&찌개", "반찬"])

        # 응답 모양과 토큰
        self.assertEqual(response.data["user"]["region"]["sigungu_name"], "유성구")
        self.assertIsNone(response.data["user"]["profile_image_url"])
        # access 토큰 안에 가입한 사용자 id가 들어 있는지
        access = AccessToken(response.data["access"])
        self.assertEqual(str(access["user_id"]), str(user.id))
        self.assertIn("refresh", response.data)
        self.assertNotIn("password", response.data["user"])

    def test_지역_없이_가입(self):
        del self.data["region_code"]

        response = self.client.post(self.url, self.data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(response.data["user"]["region"])

    def test_이메일_대소문자만_달라도_중복(self):
        User.objects.create_user(email="jongyun@example.com", password="x", nickname="other")
        self.data["email"] = "JONGYUN@example.com"

        response = self.client.post(self.url, self.data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("이미 사용 중인 이메일이에요.", response.content.decode())

    def test_비밀번호_불일치(self):
        self.data["password_confirm"] = "different1234!"

        response = self.client.post(self.url, self.data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("비밀번호가 일치하지 않아요.", response.content.decode())

    def test_약한_비밀번호(self):
        self.data["password"] = "12345678"
        self.data["password_confirm"] = "12345678"

        response = self.client.post(self.url, self.data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="jongyun@example.com").exists())

    def test_사용하지_않는_지역(self):
        self.data["region_code"] = "99999"

        response = self.client.post(self.url, self.data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("지역을 다시 선택해 주세요.", response.content.decode())


# JWT 인증 에러
class JWTErrorTests(APITestCase):
    def test_위조된_토큰은_token_invalid(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token.value")

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "token_invalid")
        self.assertEqual(
            response.data["error"]["message"], "로그인이 만료됐어요. 다시 로그인해 주세요."
        )


# 로그인 없이 쓰는 API는 만료·위조된 access가 붙어 와도 401을 내지 않음
class PublicAPITests(APITestCase):
    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token.value")

    def test_조회_API는_200(self):
        for name in ["region_list", "check_email", "check_nickname"]:
            with self.subTest(name=name):
                response = self.client.get(reverse(name))

                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_가입과_로그인은_입력_검사까지_진행(self):
        # 빈 값을 보내서 401이 아니라 입력 오류(400)가 나오면 헤더 검사를 지나간 것
        for name in ["signup", "login"]:
            with self.subTest(name=name):
                response = self.client.post(reverse(name), {}, format="json")

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


# 로그인
class LoginTests(APITestCase):
    def setUp(self):
        self.url = reverse("login")
        self.user = User.objects.create_user(
            email="taken@example.com",
            password="fridge1234!",
            nickname="dang",
        )

    def test_로그인_성공(self):
        # 가입 때와 대소문자가 달라도 같은 이메일로 봄
        data = {"email": "TAKEN@example.com", "password": "fridge1234!"}

        response = self.client.post(self.url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        access = AccessToken(response.data["access"])
        self.assertEqual(str(access["user_id"]), str(self.user.id))
        self.assertEqual(response.data["user"]["nickname"], "dang")

        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.last_login)

    def test_비밀번호가_틀리면_401(self):
        data = {"email": "taken@example.com", "password": "wrong1234!"}

        response = self.client.post(self.url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "invalid_credentials")

    def test_없는_이메일도_같은_401(self):
        data = {"email": "nobody@example.com", "password": "fridge1234!"}

        response = self.client.post(self.url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "invalid_credentials")

    def test_탈퇴한_사용자는_로그인_불가(self):
        self.user.is_active = False
        self.user.save()
        data = {"email": "taken@example.com", "password": "fridge1234!"}

        response = self.client.post(self.url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


# 토큰 재발급·로그아웃·내 정보
class TokenFlowTests(APITestCase):
    def setUp(self):
        User.objects.create_user(
            email="taken@example.com",
            password="fridge1234!",
            nickname="dang",
        )
        data = {"email": "taken@example.com", "password": "fridge1234!"}
        response = self.client.post(reverse("login"), data, format="json")
        self.access = response.data["access"]
        self.refresh = response.data["refresh"]

    def test_재발급하면_이전_refresh는_다시_못씀(self):
        url = reverse("token_refresh")

        response = self.client.post(url, {"refresh": self.refresh}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.data["refresh"], self.refresh)

        # 회전 후 이전 refresh는 블랙리스트
        response = self.client.post(url, {"refresh": self.refresh}, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "token_invalid")

    def test_로그아웃하면_refresh_무효(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access}")

        response = self.client.post(reverse("logout"), {"refresh": self.refresh}, format="json")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        response = self.client.post(
            reverse("token_refresh"), {"refresh": self.refresh}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_만료된_access가_붙어도_로그아웃은_204(self):
        # 화면을 오래 켜 둬서 메모리의 access가 만료된 상황
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token.value")

        response = self.client.post(reverse("logout"), {"refresh": self.refresh}, format="json")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # 보낸 refresh가 실제로 폐기됐는지 확인
        self.client.credentials()
        response = self.client.post(
            reverse("token_refresh"), {"refresh": self.refresh}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_내_정보(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access}")

        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["nickname"], "dang")
        self.assertIsNone(response.data["bio"])
        self.assertTrue(response.data["is_public"])

    def test_토큰_없이_내_정보는_401(self):
        response = self.client.get(reverse("me"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["error"]["code"], "not_authenticated")

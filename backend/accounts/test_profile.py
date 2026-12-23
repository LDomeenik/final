"""
프로필 수정(AUTH-03) 테스트입니다. 사진은 임시 폴더에 저장합니다.
"""

from django.urls import reverse
from rest_framework.test import APIClient

from common.test_uploads import MediaTestCase, make_file
from common.uploads import save_image

from .models import Follow, Region, User


class ProfileUpdateTests(MediaTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.region = Region.objects.create(
            region_code="30200", sido_name="대전광역시", sigungu_name="유성구"
        )
        cls.closed_region = Region.objects.create(
            region_code="99999", sido_name="없는시", sigungu_name="없는구", is_active=False
        )
        cls.user = User.objects.create_user(
            email="profile@example.com",
            password="pass1234!",
            nickname="Dang",
            bio="처음 소개",
            region=cls.region,
            household_size=2,
            preferred_cuisines=["밥"],
            is_public=False,
        )
        cls.other = User.objects.create_user(
            email="profile-other@example.com", password="pass1234!", nickname="이웃"
        )

    def setUp(self):
        self.user.refresh_from_db()
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def change(self, data, format="json"):
        return self.client.patch(reverse("me"), data, format=format)

    def assert_field_error(self, data, field):
        response = self.change(data)
        self.assertEqual(response.status_code, 400)
        self.assertIn(field, response.data["error"]["fields"])

    def test_여러_값을_한_번에_수정(self):
        response = self.change(
            {
                "nickname": "냉장고지킴이",
                "bio": "두부 좋아해요",
                "household_size": 3,
                "preferred_cuisines": ["국&찌개", "반찬"],
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["nickname"], "냉장고지킴이")
        self.user.refresh_from_db()
        self.assertEqual(self.user.nickname, "냉장고지킴이")
        self.assertEqual(self.user.bio, "두부 좋아해요")
        self.assertEqual(self.user.household_size, 3)
        self.assertEqual(self.user.preferred_cuisines, ["국&찌개", "반찬"])

    def test_보내지_않은_값은_그대로(self):
        Follow.objects.create(follower=self.other, following=self.user, status="requested")

        # 폼 형식은 빠진 체크박스를 false, 빠진 목록을 빈 목록으로 읽을 수 있어 같이 확인
        for format in ["json", "multipart"]:
            response = self.change({"bio": "소개만 변경"}, format=format)

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["auto_accepted_cnt"], 0)
            self.user.refresh_from_db()
            self.assertEqual(self.user.bio, "소개만 변경")
            self.assertEqual(self.user.nickname, "Dang")
            self.assertEqual(self.user.region, self.region)
            self.assertEqual(self.user.preferred_cuisines, ["밥"])
            self.assertFalse(self.user.is_public)
            self.assertEqual(Follow.objects.get().status, "requested")

    def test_소개만_바꿔도_공개_계정은_공개로_유지(self):
        self.user.is_public = True
        self.user.save()

        self.change({"bio": "소개만 변경"}, format="multipart")

        self.user.refresh_from_db()
        self.assertTrue(self.user.is_public)

    def test_프로필과_공개_여부를_같이_수정하면_요청_승인(self):
        Follow.objects.create(follower=self.other, following=self.user, status="requested")

        response = self.change({"nickname": "새이름", "is_public": True})

        self.assertEqual(response.data["auto_accepted_cnt"], 1)
        self.assertEqual(response.data["nickname"], "새이름")
        self.assertEqual(Follow.objects.get().status, "accepted")

    def test_선택_값_비우기(self):
        response = self.change(
            {"region_code": None, "household_size": None, "preferred_cuisines": [], "bio": ""}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["region"])
        self.assertIsNone(response.data["household_size"])
        self.assertIsNone(response.data["bio"])
        self.assertEqual(response.data["preferred_cuisines"], [])

    def test_지역_변경과_사용하지_않는_지역(self):
        new_region = Region.objects.create(
            region_code="30170", sido_name="대전광역시", sigungu_name="서구"
        )

        response = self.change({"region_code": new_region.region_code})
        self.assertEqual(response.data["region"]["sigungu_name"], "서구")

        self.assert_field_error({"region_code": self.closed_region.region_code}, "region_code")
        self.assert_field_error({"region_code": "없는값"}, "region_code")

    def test_내_닉네임은_대소문자만_바꿀_수_있음(self):
        response = self.change({"nickname": "dang"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["nickname"], "dang")

    def test_쓸_수_없는_닉네임(self):
        self.assert_field_error({"nickname": "이웃"}, "nickname")
        self.assert_field_error({"nickname": "한"}, "nickname")
        self.assert_field_error({"nickname": "가" * 21}, "nickname")
        self.assert_field_error({"nickname": "탈퇴한 사용자#1"}, "nickname")
        self.user.refresh_from_db()
        self.assertEqual(self.user.nickname, "Dang")

    def test_탈퇴한_사용자_닉네임은_가입과_중복_확인에서도_막음(self):
        data = {
            "email": "new@example.com",
            "password": "fridge1234!",
            "password_confirm": "fridge1234!",
            "nickname": "탈퇴한 사용자#1",
        }
        response = self.client.post(reverse("signup"), data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("nickname", response.data["error"]["fields"])

        response = self.client.get(reverse("check_nickname"), {"nickname": "탈퇴한 사용자#1"})
        self.assertFalse(response.data["available"])

    def test_범위를_벗어난_값(self):
        self.assert_field_error({"bio": "가" * 101}, "bio")
        self.assert_field_error({"household_size": 0}, "household_size")
        self.assert_field_error({"household_size": 11}, "household_size")
        self.assert_field_error({"preferred_cuisines": ["분식"]}, "preferred_cuisines.0")

    def test_사진_등록과_삭제(self):
        path = save_image(self.user, make_file(), "profile")

        response = self.change({"profile_image_path": path})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["profile_image_url"].endswith(path))

        # 로그인 응답에도 같은 사진 주소
        login = self.client.post(
            reverse("login"),
            {"email": "profile@example.com", "password": "pass1234!"},
            format="json",
        )
        self.assertTrue(login.data["user"]["profile_image_url"].endswith(path))

        response = self.change({"profile_image_path": ""})
        self.assertIsNone(response.data["profile_image_url"])

    def test_내가_프로필용으로_올린_사진만_가능(self):
        other_path = save_image(self.other, make_file(), "profile")
        post_path = save_image(self.user, make_file(), "post")

        self.assert_field_error({"profile_image_path": other_path}, "profile_image_path")
        self.assert_field_error({"profile_image_path": post_path}, "profile_image_path")
        self.assert_field_error(
            {"profile_image_path": "captures/1/secret.png"}, "profile_image_path"
        )

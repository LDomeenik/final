"""
이미지 업로드 API 테스트입니다. 파일은 임시 폴더에 저장합니다.
"""

import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from .uploads import is_own_image

PNG = b"\x89PNG\r\n\x1a\n" + b"fake-png-body"
JPEG = b"\xff\xd8\xff\xe0" + b"fake-jpeg-body"
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"fake-webp-body"
MB = 1024 * 1024


def make_file(content=PNG, name="photo.png", content_type="image/png"):
    return SimpleUploadedFile(name, content, content_type=content_type)


# 업로드 파일을 임시 폴더에 두고, 끝나면 지우는 테스트 기본 클래스
class MediaTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp()
        cls.media_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.media_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()


class ImageUploadTests(MediaTestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="upload@example.com", password="pass1234!", nickname="업로드"
        )
        cls.other = User.objects.create_user(
            email="upload-other@example.com", password="pass1234!", nickname="다른업로드"
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def upload(self, file=None, purpose="post"):
        data = {}
        if file is not None:
            data["image"] = file
        if purpose is not None:
            data["purpose"] = purpose
        return self.client.post(reverse("image_upload"), data, format="multipart")

    def test_이미지를_저장하고_경로와_주소를_응답(self):
        response = self.upload(make_file())

        self.assertEqual(response.status_code, 201)
        path = response.data["image_path"]
        self.assertTrue(path.startswith(f"uploads/post/{self.user.id}/"))
        self.assertEqual(response.data["url"], f"http://testserver/media/{path}")
        with default_storage.open(path, "rb") as file:
            self.assertEqual(file.read(), PNG)

    def test_확장자는_파일_내용으로_정함(self):
        cases = [(PNG, ".png"), (JPEG, ".jpg"), (WEBP, ".webp")]
        for content, extension in cases:
            with self.subTest(extension=extension):
                response = self.upload(make_file(content, name="photo.txt"))
                self.assertEqual(response.status_code, 201)
                self.assertTrue(response.data["image_path"].endswith(extension))

    def test_이름과_형식만_이미지인_파일은_400(self):
        for content in [b"<script>alert(1)</script>", b"GIF89a-fake", b""]:
            with self.subTest(content=content):
                response = self.upload(make_file(content))
                self.assertEqual(response.status_code, 400)

        response = self.upload(make_file(b"not image"))
        self.assertEqual(response.data["error"]["code"], "invalid_file")

    def test_파일이_없으면_400_invalid_file(self):
        response = self.upload()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "invalid_file")

    def test_용도별_용량_경계(self):
        # (용도, 파일 크기, 응답)
        cases = [
            ("post", 10 * MB, 201),
            ("post", 10 * MB + 1, 400),
            ("recipe_step", 10 * MB, 201),
            ("profile", 5 * MB, 201),
            ("profile", 5 * MB + 1, 400),
        ]
        for purpose, size, expected in cases:
            with self.subTest(purpose=purpose, size=size):
                content = PNG + b"0" * (size - len(PNG))
                response = self.upload(make_file(content), purpose=purpose)
                self.assertEqual(response.status_code, expected)
                if expected == 400:
                    self.assertEqual(response.data["error"]["code"], "invalid_file")

    def test_용도가_없거나_모르는_값이면_400_validation_error(self):
        for purpose in [None, "capture", "../etc"]:
            with self.subTest(purpose=purpose):
                response = self.upload(make_file(), purpose=purpose)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["error"]["code"], "validation_error")
                self.assertIn("purpose", response.data["error"]["fields"])

    def test_비회원은_401(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.upload(make_file()).status_code, 401)

    def test_본인이_그_용도로_올린_이미지만_인정(self):
        path = self.upload(make_file()).data["image_path"]
        self.assertTrue(is_own_image(self.user, path, "post"))
        self.assertFalse(is_own_image(self.other, path, "post"))
        self.assertFalse(is_own_image(self.user, path, "profile"))

    def test_없는_파일이나_다른_폴더_경로는_인정하지_않음(self):
        default_storage.save("captures/secret.png", ContentFile(PNG))
        prefix = f"uploads/post/{self.user.id}"
        paths = [
            f"{prefix}/{'0' * 32}.png",
            "captures/secret.png",
            f"{prefix}/../../../captures/secret.png",
            f"/{prefix}/{'0' * 32}.png",
            "",
        ]
        for path in paths:
            with self.subTest(path=path):
                self.assertFalse(is_own_image(self.user, path, "post"))

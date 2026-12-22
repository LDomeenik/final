"""
캡처 API(INV-01) 테스트입니다. (업로드·조회·재시도)
LLM은 가짜 응답으로 바꾸고, 업로드 파일은 임시 폴더에 저장합니다.
"""

import hashlib
import json
import shutil
import tempfile
from datetime import timedelta
from io import StringIO
from unittest import mock

import time_machine
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .llm import RecognizeError
from .models import Capture
from .services import purge_capture_images
from .tests import make_ingredient

PNG = b"\x89PNG\r\n\x1a\n" + b"fake-png-body"
JPEG = b"\xff\xd8\xff\xe0" + b"fake-jpeg-body"
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"fake-webp-body"

LLM_RESPONSE = json.dumps(
    {
        "platform": "coupang",
        "purchase_date": "2026-12-18",
        "items": [
            {"product_name": "국내산 양파, 300g, 3개", "is_food": True, "group": "양파"},
            {"product_name": "키친타월 (130매 X 6롤)", "is_food": False},
        ],
    },
    ensure_ascii=False,
)


def image(content=PNG, name="capture.png", content_type="image/png"):
    return SimpleUploadedFile(name, content, content_type=content_type)


class CaptureApiTestBase(TestCase):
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

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_user(
            email="capture-api@example.com", password="pass1234!", nickname="캡처API"
        )
        cls.other = User.objects.create_user(
            email="capture-other@example.com", password="pass1234!", nickname="다른캡처"
        )
        cls.onion = make_ingredient("양파")

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        # 가짜 LLM (상속한 테스트 클래스 모두에 적용되게 setUp에서 시작)
        patcher = mock.patch("captures.services.call_vision_llm", return_value=LLM_RESPONSE)
        self.call = patcher.start()
        self.addCleanup(patcher.stop)

    def upload(self, file=None, **extra):
        body = {"image": file or image(), **extra}
        return self.client.post(reverse("capture_create"), body, format="multipart")


# 업로드·인식 (POST /api/v1/captures/)
class CaptureCreateApiTests(CaptureApiTestBase):
    # 냉동 여부: LLM이 본 냉동 표시, 상품명의 "냉동", 응답에 없으면 False
    def test_is_frozen(self):
        self.call.return_value = json.dumps(
            {
                "items": [
                    {"product_name": "대패삼겹살 1kg", "is_food": True, "is_frozen": True},
                    {"product_name": "냉동 블루베리 1kg", "is_food": True, "is_frozen": False},
                    {"product_name": "국내산 양파", "is_food": True},
                ]
            }
        )

        items = self.upload().json()["items"]

        self.assertEqual([item["is_frozen"] for item in items], [True, True, False])

    def test_인식_성공이면_201과_품목(self):
        response = self.upload()

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["status"], "recognized")
        self.assertEqual(data["purchase_date"], "2026-12-18")
        self.assertIsNone(data["error_message"])
        self.assertEqual(data["warnings"], [])
        onion, towel = data["items"]
        self.assertEqual(onion["raw_product_name"], "국내산 양파, 300g, 3개")
        self.assertEqual(onion["predicted_ingredient"]["ingredient_name"], "양파")
        self.assertEqual(onion["predicted_ingredient"]["group_name"], "양파")
        self.assertFalse(towel["is_food"])
        self.assertIsNone(towel["predicted_ingredient"])
        self.assertTrue(data["image_url"].startswith("http://testserver/media/captures/"))

        capture = Capture.objects.get()
        self.assertEqual(capture.user, self.user)
        self.assertEqual(capture.image_hash, hashlib.sha256(PNG).hexdigest())

    def test_jpg_webp도_가능(self):
        self.assertEqual(self.upload(image(JPEG, "a.jpg", "image/jpeg")).status_code, 201)
        self.assertEqual(self.upload(image(WEBP, "a.webp", "image/webp")).status_code, 201)

    def test_품목이_없으면_no_items_found(self):
        self.call.return_value = json.dumps({"platform": None, "purchase_date": None, "items": []})

        response = self.upload()

        self.assertEqual(response.json()["warnings"], ["no_items_found"])

    def test_인식_실패도_201과_failed(self):
        self.call.side_effect = RecognizeError("LLM 호출 실패: <urlopen error timed out>")

        response = self.upload()

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["status"], "failed")
        self.assertEqual(data["error_message"], "인식 시간이 초과됐어요. 다시 시도해 주세요.")
        self.assertEqual(data["items"], [])

    def test_이미지가_아니면_400_invalid_file(self):
        cases = [
            image(b"GIF89a....", "a.gif", "image/gif"),
            image(b"hello", "fake.png", "image/png"),  # 이름만 png
        ]
        for file in cases:
            with self.subTest(name=file.name):
                response = self.upload(file)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["error"]["code"], "invalid_file")
        self.call.assert_not_called()

    def test_이미지가_없으면_400_invalid_file(self):
        response = self.client.post(reverse("capture_create"), {}, format="multipart")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_file")

    @mock.patch("captures.services.MAX_IMAGE_BYTES", 10)
    def test_용량을_넘으면_400(self):
        response = self.upload()

        self.assertEqual(response.status_code, 400)
        self.assertIn("10MB", response.json()["error"]["message"])

    def test_확정한_캡처와_같은_이미지면_409_LLM_호출_없음(self):
        confirmed = Capture.objects.create(
            user=self.user,
            image_path="captures/old.png",
            image_hash=hashlib.sha256(PNG).hexdigest(),
            status=Capture.Status.CONFIRMED,
            confirmed_at=timezone.now(),
        )

        response = self.upload()

        self.assertEqual(response.status_code, 409)
        error = response.json()["error"]
        self.assertEqual(error["code"], "duplicate_capture")
        self.assertEqual(error["detail"]["capture_id"], confirmed.capture_id)
        self.call.assert_not_called()
        self.assertEqual(Capture.objects.count(), 1)  # 새 캡처를 만들지 않음

        # 계속하면 allow_duplicate=true로 다시 요청
        self.assertEqual(self.upload(allow_duplicate="true").status_code, 201)

    def test_확정_전이거나_다른_사람의_캡처는_중복이_아님(self):
        image_hash = hashlib.sha256(PNG).hexdigest()
        Capture.objects.create(user=self.user, image_path="a.png", image_hash=image_hash)
        Capture.objects.create(
            user=self.other,
            image_path="b.png",
            image_hash=image_hash,
            status=Capture.Status.CONFIRMED,
            confirmed_at=timezone.now(),
        )

        self.assertEqual(self.upload().status_code, 201)

    def test_로그인하지_않으면_401(self):
        self.client.force_authenticate(user=None)

        self.assertEqual(self.upload().status_code, 401)


# 조회·재시도 (GET /api/v1/captures/{id}/, POST /api/v1/captures/{id}/retry/)
class CaptureDetailRetryApiTests(CaptureApiTestBase):
    def test_조회는_업로드와_같은_형식(self):
        created = self.upload().json()

        response = self.client.get(reverse("capture_detail", args=[created["capture_id"]]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), created)

    def test_다른_사람의_캡처는_404(self):
        capture_id = self.upload().json()["capture_id"]
        self.client.force_authenticate(user=self.other)

        self.assertEqual(
            self.client.get(reverse("capture_detail", args=[capture_id])).status_code, 404
        )
        self.assertEqual(
            self.client.post(reverse("capture_retry", args=[capture_id])).status_code, 404
        )

    def test_원본을_지운_캡처는_image_url_null(self):
        capture_id = self.upload().json()["capture_id"]
        Capture.objects.filter(pk=capture_id).update(image_path=None)

        response = self.client.get(reverse("capture_detail", args=[capture_id]))

        self.assertIsNone(response.json()["image_url"])

    def test_실패한_캡처를_다시_인식(self):
        self.call.side_effect = RecognizeError("LLM 호출 실패: HTTP 503")
        capture_id = self.upload().json()["capture_id"]
        self.call.side_effect = None

        response = self.client.post(reverse("capture_retry", args=[capture_id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "recognized")
        self.assertEqual(len(response.json()["items"]), 2)
        # 저장해 둔 원본 이미지로 다시 호출
        self.assertEqual(self.call.call_args.args[:2], (PNG, "image/png"))

    def test_실패가_아니면_재시도_409(self):
        capture_id = self.upload().json()["capture_id"]

        response = self.client.post(reverse("capture_retry", args=[capture_id]))

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "conflict")


# 확정 후 7일 지난 원본 삭제 (관리 명령 purge_capture_images)
class PurgeCaptureImagesTests(CaptureApiTestBase):
    def make_capture(self, status, confirmed_at=None):
        path = default_storage.save("captures/purge.png", ContentFile(PNG))
        return Capture.objects.create(
            user=self.user,
            image_path=path,
            image_hash="p" * 64,
            status=status,
            confirmed_at=confirmed_at,
        )

    def test_확정_후_7일_지난_원본만_지움(self):
        now = timezone.now()
        old = self.make_capture(Capture.Status.CONFIRMED, now - timedelta(days=7, minutes=1))
        recent = self.make_capture(Capture.Status.CONFIRMED, now - timedelta(days=6))
        unconfirmed = self.make_capture(Capture.Status.RECOGNIZED)
        old_path = old.image_path

        output = StringIO()
        with time_machine.travel(now, tick=False):
            call_command("purge_capture_images", stdout=output)

        self.assertIn("1개", output.getvalue())
        old.refresh_from_db()
        self.assertIsNone(old.image_path)
        self.assertEqual(old.image_deleted_at, now)
        self.assertFalse(default_storage.exists(old_path))
        for capture in (recent, unconfirmed):
            capture.refresh_from_db()
            self.assertTrue(default_storage.exists(capture.image_path))
        # 인식 기록은 남김
        self.assertTrue(Capture.objects.filter(pk=old.pk).exists())

    def test_두_번_실행해도_결과가_같음(self):
        now = timezone.now()
        old = self.make_capture(Capture.Status.CONFIRMED, now - timedelta(days=8))
        default_storage.delete(old.image_path)  # 파일이 이미 없어도

        self.assertEqual(purge_capture_images(now), 1)
        self.assertEqual(purge_capture_images(now), 0)

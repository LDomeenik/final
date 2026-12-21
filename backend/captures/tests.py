"""
캡처 인식(INV-01) 테스트입니다.
"""

import json
from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from .llm import RecognizeError, call_vision_llm
from .models import Capture
from .prompts import PROMPT_VERSION
from .services import normalize_product_name, recognize_capture


# 상품명 다듬기 (상품명 끝의 개수 떼기, 띄어쓰기 정리)
class NormalizeProductNameTests(SimpleTestCase):
    def check(self, cases):
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(normalize_product_name(raw), expected)

    def test_끝의_개수를_뗌(self):
        self.check(
            [
                ("곰곰 신선한 대란, 10구, 1개", "곰곰 신선한 대란, 10구"),
                ("상하목장 유기농인증 우유, 750ml, 2개", "상하목장 유기농인증 우유, 750ml"),
                ("못난이 한입 삼겹살 (냉동), 800g, 1팩", "못난이 한입 삼겹살 (냉동), 800g"),
                ("삼양 임꺽정 떡갈비 1.2kg - 2개", "삼양 임꺽정 떡갈비 1.2kg"),
            ]
        )

    def test_끝의_개수가_여러_번이면_모두_뗌(self):
        self.check(
            [
                ("국내산 세척 무, 1개입, 1개", "국내산 세척 무"),
                ("무연골 대패 삼겹살 (냉동), 1kg, 1개입", "무연골 대패 삼겹살 (냉동), 1kg"),
            ]
        )

    def test_개수가_아니거나_구분자가_없으면_그대로(self):
        names = [
            "[KF365] 무 1통",
            "[KF365] GAP 밀양 깻잎 3속",
            "[호정가] 왕찹쌀약과 (대) 10개입",  # 쉼표 없이 붙은 개수는 상품 구성
            "아이얌 알이 꽉찬 순찐밤, 2개, 밤, 50g",  # 끝이 개수가 아님
            "[쉬크] 인튜이션 (제모기+날 4개입)_민트",
        ]
        self.check([(name, name) for name in names])

    def test_띄어쓰기를_한_칸으로(self):
        self.check(
            [
                ("  [KF365]  흙대파   1단 1kg ", "[KF365] 흙대파 1단 1kg"),
                ("국내산 양파 ,  300g ,  3개", "국내산 양파 , 300g"),
            ]
        )

    def test_모두_개수면_원문을_남김(self):
        # 다 떼고 나면 비는 경우: 비교 값이 빈 글자가 되지 않게
        self.check([("1개", "1개")])


# 인식 결과 저장 (LLM은 가짜 응답으로 바꿔서 확인)
@mock.patch("captures.services.call_vision_llm")
class RecognizeCaptureTests(TestCase):
    TODAY = date(2026, 12, 21)

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="capture@example.com", password="pass1234!", nickname="캡처"
        )

    def setUp(self):
        self.capture = Capture.objects.create(
            user=self.user, image_path="captures/a.png", image_hash="a" * 64
        )

    def recognize(self):
        recognize_capture(self.capture, b"image", "image/png", today=self.TODAY)
        self.capture.refresh_from_db()
        return self.capture

    def response(self, **overrides):
        body = {
            "platform": "coupang",
            "purchase_date": "2026-12-18",
            "items": [
                {"product_name": "곰곰 신선한 대란, 10구, 1개", "is_food": True},
                {"product_name": "키친타월 (130매 X 6롤)", "is_food": False},
            ],
        }
        body.update(overrides)
        return json.dumps(body, ensure_ascii=False)

    def test_정상_응답이면_품목을_저장하고_인식_완료(self, call):
        call.return_value = self.response()

        capture = self.recognize()

        self.assertEqual(capture.status, Capture.Status.RECOGNIZED)
        self.assertEqual(capture.platform, "coupang")
        self.assertEqual(capture.purchase_date, date(2026, 12, 18))
        self.assertEqual(capture.prompt_version, PROMPT_VERSION)
        self.assertEqual(capture.llm_model, "gemini-3.5-flash-lite")
        self.assertEqual(capture.llm_response["items"][0]["is_food"], True)
        self.assertIsNone(capture.error_message)
        items = list(capture.items.values_list("raw_product_name", "predicted_is_food"))
        self.assertEqual(
            items, [("곰곰 신선한 대란, 10구, 1개", True), ("키친타월 (130매 X 6롤)", False)]
        )

    def test_코드_블록으로_감싸도_인식(self, call):
        call.return_value = f"```json\n{self.response()}\n```"

        self.assertEqual(self.recognize().status, Capture.Status.RECOGNIZED)

    def test_스키마가_다르면_실패로_저장하고_품목_없음(self, call):
        call.return_value = '{"items": [{"product_name": "두부"}]}'  # is_food 없음

        capture = self.recognize()

        self.assertEqual(capture.status, Capture.Status.FAILED)
        self.assertIn("형식", capture.error_message)
        self.assertIsNone(capture.llm_response)
        self.assertFalse(capture.items.exists())

    def test_JSON이_아니면_실패(self, call):
        call.return_value = "죄송하지만 읽을 수 없어요."

        self.assertEqual(self.recognize().status, Capture.Status.FAILED)

    def test_LLM_호출_실패면_사유를_저장(self, call):
        call.side_effect = RecognizeError("LLM 호출 실패: HTTP 503")

        capture = self.recognize()

        self.assertEqual(capture.status, Capture.Status.FAILED)
        self.assertEqual(capture.error_message, "LLM 호출 실패: HTTP 503")

    def test_품목이_없어도_인식_완료(self, call):
        call.return_value = self.response(items=[])

        capture = self.recognize()

        self.assertEqual(capture.status, Capture.Status.RECOGNIZED)
        self.assertFalse(capture.items.exists())

    def test_목록에_없는_구매처는_other(self, call):
        call.return_value = self.response(platform="Homeplus")

        self.assertEqual(self.recognize().platform, "other")

    def test_미래_구매일은_비움(self, call):
        call.return_value = self.response(purchase_date="2026-12-25")

        self.assertIsNone(self.recognize().purchase_date)

    def test_다시_인식하면_이전_품목을_지우고_새로_저장(self, call):
        call.return_value = self.response()
        self.recognize()
        call.return_value = self.response(
            items=[{"product_name": "[KF365] 흙대파 1단 1kg", "is_food": True}]
        )

        capture = self.recognize()

        self.assertEqual(capture.items.count(), 1)

    def test_실패_뒤_재시도에서_성공하면_사유를_지움(self, call):
        call.side_effect = RecognizeError("시간 초과")
        self.recognize()
        call.side_effect = None
        call.return_value = self.response()

        capture = self.recognize()

        self.assertEqual(capture.status, Capture.Status.RECOGNIZED)
        self.assertIsNone(capture.error_message)


# LLM 호출 설정 확인 (실제로 호출하지 않음)
class CallVisionLlmTests(SimpleTestCase):
    @override_settings(CAPTURE_LLM_API_KEY="", CAPTURE_LLM_BASE_URL="")
    def test_키나_주소가_없으면_RecognizeError(self):
        with self.assertRaises(RecognizeError):
            call_vision_llm(b"image", "image/png", date(2026, 12, 21))
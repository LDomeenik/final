"""
공통 에러 응답 형식을 확인하는 테스트입니다.
"""

from django.urls import reverse
from django.test import SimpleTestCase

from rest_framework import status
from rest_framework.test import APITestCase

from .exceptions import flatten_errors


# 공통 에러 응답 형식
class ErrorResponsesFormatTest(APITestCase):
    def test_입력값_오류는_공통_에러_형식으로_반환(self):
        response = self.client.post(reverse("signup"), {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

        error = response.data["error"]
        self.assertEqual(error["code"], "validation_error")
        self.assertEqual(error["message"], "입력값을 확인해 주세요.")
        self.assertIn("email", error["fields"])


# 오류 필드 펼치기
class FlattenErrorsTests(SimpleTestCase):
    def test_한_단계는_그대로(self):
        self.assertEqual(flatten_errors({"nickname": ["중복"]}), {"nickname": ["중복"]})

    def test_딕셔너리_번호로_온_항목_오류를_펼침(self):
        data = {"items": {1: {"quantity": ["필수"], "unit": ["모름"]}}}
        self.assertEqual(
            flatten_errors(data),
            {"items.1.quantity": ["필수"], "items.1.unit": ["모름"]},
        )

    def test_리스트로_온_항목_오류를_펼침(self):
        data = {"items": [{}, {"quantity": ["필수"]}]}
        self.assertEqual(flatten_errors(data), {"items.1.quantity": ["필수"]})

    def test_목록_자체의_오류는_목록_키에(self):
        self.assertEqual(flatten_errors({"items": ["1~20개"]}), {"items": ["1~20개"]})

    def test_필드가_없는_오류는_non_field_errors(self):
        self.assertEqual(flatten_errors(["잘못된 요청"]), {"non_field_errors": ["잘못된 요청"]})

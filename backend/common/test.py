"""
공통 에러 응답 형식을 확인하는 테스트입니다.
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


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

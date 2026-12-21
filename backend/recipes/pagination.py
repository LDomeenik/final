"""
레시피 목록의 페이지 나누기입니다. (API 명세 0.3 페이지 번호 방식)
"""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


# 12개씩, 응답 모양만 API 명세에 맞춤
class RecipePagination(PageNumberPagination):
    page_size = 12

    def get_paginated_response(self, data):
        # 마지막 페이지면 다음 번호가 없음
        next_page = None
        if self.page.has_next():
            next_page = self.page.next_page_number()

        return Response(
            {
                "results": data,
                "count": self.page.paginator.count,
                "page": self.page.number,
                "next": next_page,
                "has_next": self.page.has_next(),
            }
        )

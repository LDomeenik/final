"""
커서 방식 페이지 나누기의 공통 응답 모양입니다. (API 명세 0.3)
"""

from urllib.parse import parse_qs, urlsplit

from rest_framework.pagination import CursorPagination
from rest_framework.response import Response


# 페이지 크기와 정렬은 상속한 쪽에서 정함
class ApiCursorPagination(CursorPagination):
    def get_paginated_response(self, data):
        # DRF는 다음 주소 전체를 주므로, 명세대로 cursor 값만 꺼냄 (마지막이면 null)
        next_cursor = None
        link = self.get_next_link()
        if link is not None:
            query = parse_qs(urlsplit(link).query)
            next_cursor = query[self.cursor_query_param][0]

        return Response(
            {
                "results": data,
                "next": next_cursor,
                "has_next": self.has_next,
            }
        )

"""
피드의 페이지 나누기입니다. (API 명세 0.3 커서 방식)
"""

from urllib.parse import parse_qs, urlsplit

from rest_framework.pagination import CursorPagination
from rest_framework.response import Response


# 최신순 10개씩, 응답 모양만 API 명세에 맞춤
class FeedPagination(CursorPagination):
    page_size = 10
    ordering = ("-created_at", "-post_id")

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

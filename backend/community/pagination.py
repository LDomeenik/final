"""
피드의 페이지 나누기입니다. (API 명세 0.3 커서 방식)
"""

from common.pagination import ApiCursorPagination


# 최신순 10개씩
class FeedPagination(ApiCursorPagination):
    page_size = 10
    ordering = ("-created_at", "-post_id")

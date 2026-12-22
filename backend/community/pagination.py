"""
피드와 나눔 목록의 페이지 나누기입니다. (API 명세 0.3 커서 방식)
"""

from common.pagination import ApiCursorPagination


# 최신순 10개씩
class FeedPagination(ApiCursorPagination):
    page_size = 10
    ordering = ("-created_at", "-post_id")


# 최신순 10개씩, 거래가 끝난 글은 아래로 (sort_at은 share_services.get_shares가 붙인 값)
class SharePagination(ApiCursorPagination):
    page_size = 10
    ordering = ("-sort_at", "-post_id")

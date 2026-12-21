"""
커뮤니티 API입니다. (COM-01)
조회·저장은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from rest_framework.decorators import api_view

from .pagination import FeedPagination
from .serializers import FeedCardSerializer, FeedQuerySerializer
from .services import get_feed


# 피드 목록 (GET /posts/feed/, 최신순 10개씩)
@api_view(["GET"])
def feed_list(request):
    query = FeedQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)

    posts = get_feed(request.user, query.validated_data["type"])

    paginator = FeedPagination()
    page = paginator.paginate_queryset(posts, request)
    serializer = FeedCardSerializer(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)

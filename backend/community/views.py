"""
커뮤니티 API입니다. (COM-01·04)
조회·저장은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from .pagination import FeedPagination
from .serializers import FeedCardSerializer, FeedQuerySerializer, PostDetailSerializer
from .services import get_feed, get_visible_post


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


# 게시글 상세 (GET /posts/{post_id}/)
@api_view(["GET"])
def post_detail(request, post_id):
    post = get_visible_post(request.user, post_id)
    return Response(PostDetailSerializer(post, context={"request": request}).data)

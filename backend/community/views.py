"""
커뮤니티 API입니다. (COM-01·02·04·08)
조회·저장은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .pagination import FeedPagination
from .serializers import (
    BragCreateSerializer,
    FeedCardSerializer,
    FeedQuerySerializer,
    PostDetailSerializer,
    PostUpdateSerializer,
)
from .services import (
    add_reaction,
    create_brag_post,
    delete_post,
    get_feed,
    get_my_post,
    get_visible_post,
    remove_reaction,
    update_post,
)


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


# 게시글 상세 응답 (작성·수정한 뒤에도 저장된 값을 다시 읽어 같은 모양으로 응답)
def post_response(request, post_id, status_code=status.HTTP_200_OK):
    post = get_visible_post(request.user, post_id)
    serializer = PostDetailSerializer(post, context={"request": request})
    return Response(serializer.data, status=status_code)


# 자랑 글 작성 (POST /posts/feed/brag/)
@api_view(["POST"])
def brag_create(request):
    serializer = BragCreateSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    post = create_brag_post(
        request.user, data["content"], data["image_paths"], completion=data["completion_id"]
    )
    return post_response(request, post.post_id, status.HTTP_201_CREATED)


# 게시글 상세 (GET) · 수정 (PATCH) · 삭제 (DELETE), /posts/{post_id}/
@api_view(["GET", "PATCH", "DELETE"])
def post_detail(request, post_id):
    if request.method == "GET":
        return post_response(request, post_id)

    # 수정·삭제는 작성자만
    post = get_my_post(request.user, post_id)

    if request.method == "DELETE":
        delete_post(post)
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = PostUpdateSerializer(
        data=request.data, partial=True, context={"request": request, "post": post}
    )
    serializer.is_valid(raise_exception=True)
    update_post(post, **serializer.validated_data)
    return post_response(request, post_id)


# 좋아요 누르기 (POST) · 취소 (DELETE), /posts/{post_id}/reaction/
@api_view(["POST", "DELETE"])
def post_reaction(request, post_id):
    """
    같은 요청을 여러 번 보내도 결과가 같고, 처리한 뒤의 현재 상태를 응답합니다.
    """

    post = get_visible_post(request.user, post_id)
    if request.method == "POST":
        add_reaction(request.user, post)
    else:
        remove_reaction(request.user, post)

    return Response(
        {
            "is_reacted": request.method == "POST",
            "reaction_cnt": post.reactions.count(),
        }
    )

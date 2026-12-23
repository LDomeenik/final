"""
커뮤니티 API입니다. (COM-01~08)
조회·저장은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.serializers import region_summary
from scores.badge_services import award_badges, summarize_awarded

from .badge_tags import add_writing_badges
from .models import Post
from .pagination import FeedPagination, SharePagination
from .recipe_post_serializers import RecipePostSerializer, get_recipe_form
from .recipe_post_services import (
    create_recipe_post,
    delete_recipe_post,
    get_shared_recipe,
    update_recipe_post,
)
from .serializers import (
    BragCreateSerializer,
    CommentCreateSerializer,
    CommentSerializer,
    CommentTreeSerializer,
    CommentUpdateSerializer,
    FeedCardSerializer,
    FeedQuerySerializer,
    LinkableCompletionSerializer,
    PostDetailSerializer,
    PostUpdateSerializer,
)
from .services import (
    add_reaction,
    check_commentable,
    create_brag_post,
    create_comment,
    delete_comment,
    delete_post,
    get_comment_tree,
    get_feed,
    get_linkable_completions,
    get_my_comment,
    get_my_post,
    get_visible_post,
    remove_reaction,
    update_comment,
    update_post,
)
from .share_serializers import (
    ShareCreateSerializer,
    ShareQuerySerializer,
    ShareRowSerializer,
    ShareUpdateSerializer,
    TradeStatusSerializer,
    UserPostQuerySerializer,
)
from .share_services import change_trade_status, create_share, get_shares, update_share


# 피드 목록 (GET /posts/feed/, 최신순 10개씩)
@api_view(["GET"])
def feed_list(request):
    query = FeedQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)

    posts = get_feed(request.user, query.validated_data["type"], query.validated_data["scope"])
    return feed_response(request, posts)


# 사용자의 글 목록 (GET /users/{user_id}/posts/, board=feed / share)
@api_view(["GET"])
def user_post_list(request, user_id):
    """
    볼 수 없는 비공개 계정이면 피드는 빈 목록이고, 나눔 글은 그대로 보입니다.
    """

    owner = get_object_or_404(get_user_model(), id=user_id)
    query = UserPostQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)

    if query.validated_data["board"] == Post.Board.SHARE:
        return share_response(request, get_shares(request.user).filter(author=owner))
    return feed_response(request, get_feed(request.user).filter(author=owner))


# 피드 카드 10개 응답
def feed_response(request, posts):
    paginator = FeedPagination()
    page = paginator.paginate_queryset(posts, request)
    serializer = FeedCardSerializer(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


# 나눔 목록 (GET) · 나눔 글 작성 (POST), /posts/share/
@api_view(["GET", "POST"])
def share_list(request):
    if request.method == "POST":
        serializer = ShareCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        post = create_share(request.user, serializer.validated_data)
        return post_response(request, post.post_id, status.HTTP_201_CREATED)

    query = ShareQuerySerializer(data=request.query_params, context={"request": request})
    query.is_valid(raise_exception=True)

    # 활동 지역이 없는 사용자는 전체 지역을 보여 주고, 화면에서 지역 설정을 안내
    region = query.validated_data["region_code"]
    response = share_response(request, get_shares(request.user, **query.get_filters()))
    response.data["region"] = region_summary(region)
    response.data["region_required"] = request.user.region is None
    return response


# 나눔 글 10개 응답
def share_response(request, posts):
    paginator = SharePagination()
    page = paginator.paginate_queryset(posts, request)
    serializer = ShareRowSerializer(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


# 거래 상태 변경 (POST /posts/{post_id}/trade-status/)
@api_view(["POST"])
def trade_status(request, post_id):
    post = get_my_post(request.user, post_id)
    serializer = TradeStatusSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    result = change_trade_status(post, serializer.validated_data["trade_status"])
    result["badges_earned"] = summarize_awarded(award_badges(request.user))
    return Response(result)


# 자랑 글에 연결할 수 있는 완료 기록 (GET /posts/feed/completions/, 최근 7일이라 나누지 않고 전부)
@api_view(["GET"])
def linkable_completion_list(request):
    completions = get_linkable_completions(request.user)
    return Response({"results": LinkableCompletionSerializer(completions, many=True).data})


# 게시글 상세 응답 (작성·수정한 뒤에도 저장된 값을 다시 읽어 같은 모양으로 응답)
def post_response(request, post_id, status_code=status.HTTP_200_OK):
    post = get_visible_post(request.user, post_id)
    data = PostDetailSerializer(post, context={"request": request}).data

    if post.board == Post.Board.SHARE:
        return Response(data, status=status_code)

    # 내 레시피 공유 글이면 수정 화면에 채울 값도 함께 (아니면 null)
    data["feed"]["recipe_form"] = None
    recipe = get_shared_recipe(post)
    if recipe is not None and data["is_mine"]:
        data["feed"]["recipe_form"] = get_recipe_form(recipe, request)
    return Response(data, status=status_code)


# 피드 글 작성 응답: 게시글 상세 + 이 글로 받은 뱃지
def created_feed_response(request, post):
    badges = award_badges(request.user)
    add_writing_badges(post, badges)
    response = post_response(request, post.post_id, status.HTTP_201_CREATED)
    response.data["badges_earned"] = summarize_awarded(badges)
    return response


# 자랑 글 작성 (POST /posts/feed/brag/)
@api_view(["POST"])
def brag_create(request):
    serializer = BragCreateSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    post = create_brag_post(
        request.user,
        data["content"],
        data["image_paths"],
        completion=data["completion_id"],
        badges=data.get("badge_codes", []),
    )
    return created_feed_response(request, post)


# 레시피 공유 글 작성 (POST /posts/feed/recipe/)
@api_view(["POST"])
def recipe_post_create(request):
    serializer = RecipePostSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    post = create_recipe_post(request.user, serializer.validated_data)
    return created_feed_response(request, post)


# 게시글 상세 (GET) · 수정 (PATCH) · 삭제 (DELETE), /posts/{post_id}/
@api_view(["GET", "PATCH", "DELETE"])
def post_detail(request, post_id):
    if request.method == "GET":
        return post_response(request, post_id)

    # 수정·삭제는 작성자만
    post = get_my_post(request.user, post_id)
    recipe = get_shared_recipe(post)

    if request.method == "DELETE":
        if recipe is not None:
            delete_recipe_post(post, recipe)
        else:
            delete_post(post)
        return Response(status=status.HTTP_204_NO_CONTENT)

    # 레시피 공유 글은 양식 전체를 다시 받음 (재료·순서를 일부만 바꾸면 어긋나기 쉬워서)
    if recipe is not None:
        serializer = RecipePostSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        update_recipe_post(post, recipe, serializer.validated_data)
        return post_response(request, post_id)

    if post.board == Post.Board.SHARE:
        serializer = ShareUpdateSerializer(
            data=request.data, partial=True, context={"request": request, "post": post}
        )
        serializer.is_valid(raise_exception=True)
        update_share(post, serializer.validated_data)
        return post_response(request, post_id)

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


# 댓글 목록 (GET) · 작성 (POST), /posts/{post_id}/comments/
@api_view(["GET", "POST"])
def comment_list(request, post_id):
    context = {"request": request}

    # 목록: 나누지 않고 전부, 답글은 댓글 안에 (삭제된 글은 상세와 같이 404)
    if request.method == "GET":
        post = get_visible_post(request.user, post_id)
        comments = get_comment_tree(post)
        return Response(
            {"results": CommentTreeSerializer(comments, many=True, context=context).data}
        )

    post = check_commentable(request.user, post_id)
    serializer = CommentCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    comment = create_comment(request.user, post, **serializer.validated_data)
    return Response(
        CommentSerializer(comment, context=context).data, status=status.HTTP_201_CREATED
    )


# 댓글 수정 (PATCH) · 삭제 (DELETE), /comments/{comment_id}/
@api_view(["PATCH", "DELETE"])
def comment_detail(request, comment_id):
    comment = get_my_comment(request.user, comment_id)

    # 삭제는 글이 삭제됐거나 비공개로 바뀐 뒤에도 할 수 있음 (내가 남긴 글을 지울 수 있게)
    if request.method == "DELETE":
        delete_comment(comment)
        return Response(status=status.HTTP_204_NO_CONTENT)

    check_commentable(request.user, comment.post_id)
    serializer = CommentUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_comment(comment, serializer.validated_data["content"])
    return Response(CommentSerializer(comment, context={"request": request}).data)

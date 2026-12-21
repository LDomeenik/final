"""
커뮤니티 조회·저장 로직입니다.
"""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound, PermissionDenied

from .models import Post

# 레시피의 큰 컬럼 (글에는 이름만 필요해서 조회하지 않음)
RECIPE_LARGE_COLUMNS = [
    "feed_detail__recipe__embedding",
    "feed_detail__recipe__raw_payload",
    "feed_detail__recipe__steps",
]


# 화면에 필요한 값을 한 번에 불러오는 피드 글 (글 수와 상관없이 쿼리 2번: 글, 사진)
def get_feed_posts():
    return (
        Post.objects.filter(board=Post.Board.FEED)
        .select_related("author", "feed_detail__completion", "feed_detail__recipe")
        .defer(*RECIPE_LARGE_COLUMNS)
        .prefetch_related("images")
    )


# 피드 목록 (GET /posts/feed/)
def get_feed(user, feed_type="all"):
    """
    - user: 보는 사람
    - feed_type: all이면 전체, brag / recipe면 그 종류만
    - 반환: 삭제된 글과 볼 권한이 없는 비공개 글을 뺀 글 (정렬은 FeedPagination)

    비공개 계정의 글은 지금은 본인에게만 보입니다. (승인된 팔로워 조건은 COM-09에서 추가)
    """

    posts = get_feed_posts().filter(is_deleted=False)
    posts = posts.filter(Q(author__is_public=True) | Q(author=user))
    if feed_type != "all":
        posts = posts.filter(feed_detail__feed_type=feed_type)
    return posts


# 볼 수 있는 글 하나 (상세·댓글·좋아요 공통)
def get_visible_post(user, post_id):
    """
    - user: 보는 사람
    - post_id: 게시글 번호
    - 없는 글과 삭제된 글은 404, 볼 권한이 없는 비공개 글은 403
    """

    post = get_object_or_404(get_feed_posts(), post_id=post_id)
    if post.is_deleted:
        raise NotFound("삭제된 게시글이에요")
    if not post.author.is_public and post.author != user:
        raise PermissionDenied("비공개 계정의 게시글이에요")
    return post

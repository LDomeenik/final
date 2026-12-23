"""
커뮤니티 조회·저장 로직입니다.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Exists, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from accounts.follow_services import can_view_user, get_following_ids, visible_author_condition
from common.exceptions import ConflictError
from notifications.models import Notification
from notifications.services import create_notification
from recipes.models import Recipe, RecipeCompletion
from recipes.services import visible_recipe_condition

from .models import Comment, FeedDetail, Post, PostImage, PostReaction

# 자랑 글에 연결할 수 있는 완료 기록 기간
COMPLETION_LINK_PERIOD = timedelta(days=7)

# 레시피의 큰 컬럼 (글에는 이름만 필요해서 조회하지 않음)
RECIPE_LARGE_COLUMNS = [
    "feed_detail__recipe__embedding",
    "feed_detail__recipe__raw_payload",
    "feed_detail__recipe__steps",
]


# 글마다 딸린 행의 수를 세는 서브쿼리 (0개면 0)
def count_by_post(rows):
    """
    반응과 댓글을 한 번에 조인하면 서로 곱해져 개수가 틀리므로 따로 셉니다.

    - rows: 셀 대상 (PostReaction, Comment의 queryset)
    """

    counts = rows.filter(post=OuterRef("pk")).order_by().values("post").annotate(cnt=Count("pk"))
    return Coalesce(Subquery(counts.values("cnt")), 0, output_field=IntegerField())


# 화면에 필요한 값을 한 번에 불러오는 글 (피드·나눔 공통, 글 수와 상관없이 쿼리 2번: 글, 사진)
def get_posts(user):
    """
    - user: 보는 사람 (내 반응 여부 확인용)
    - 글마다 붙이는 값: reaction_cnt, is_reacted, comment_cnt (삭제된 댓글은 세지 않음),
      is_recipe_visible (연결된 레시피가 볼 수 없는 비공개 계정의 것이면 False)
    """

    visible_recipes = Recipe.objects.filter(
        visible_recipe_condition(user), pk=OuterRef("feed_detail__recipe")
    )

    my_reactions = PostReaction.objects.filter(post=OuterRef("pk"), user=user)
    return (
        Post.objects.annotate(
            reaction_cnt=count_by_post(PostReaction.objects.all()),
            is_reacted=Exists(my_reactions),
            comment_cnt=count_by_post(Comment.objects.filter(is_deleted=False)),
            is_recipe_visible=Exists(visible_recipes),
        )
        .select_related(
            "author",
            "feed_detail__completion",
            "feed_detail__recipe",
            "share_detail__region",
            "share_detail__item__ingredient",
        )
        .defer(*RECIPE_LARGE_COLUMNS)
        .prefetch_related("images", "feed_detail__badges__badge")
    )


# 피드 목록 (GET /posts/feed/)
def get_feed(user, feed_type="all", scope="all"):
    """
    - user: 보는 사람
    - feed_type: all이면 전체, brag / recipe면 그 종류만
    - scope: all이면 전체, following이면 내가 팔로우하는 사람(승인된 팔로우)의 글만
    - 반환: 삭제된 글과 볼 권한이 없는 비공개 글을 뺀 글 (정렬은 FeedPagination)
    """

    posts = get_posts(user).filter(board=Post.Board.FEED, is_deleted=False)
    if scope == "following":
        posts = posts.filter(author_id__in=get_following_ids(user))
    else:
        posts = posts.filter(visible_author_condition(user))
    if feed_type != "all":
        posts = posts.filter(feed_detail__feed_type=feed_type)
    return posts


# 볼 수 있는 글 하나 (상세·댓글·좋아요 공통)
def get_visible_post(user, post_id):
    """
    - user: 보는 사람
    - post_id: 게시글 번호
    - 없는 글과 삭제된 글은 404, 볼 권한이 없는 비공개 글은 403
    - 나눔 글은 비공개 계정이 써도 모두 볼 수 있음
    """

    post = get_object_or_404(get_posts(user), post_id=post_id)
    if post.is_deleted:
        raise NotFound("삭제된 게시글이에요")
    if post.board == Post.Board.FEED and not can_view_user(user, post.author):
        raise PermissionDenied("비공개 계정의 게시글이에요")
    return post


# 자랑 글에 연결할 수 있는 완료 기록 (최근 7일 안의 내 기록)
def get_linkable_completions(user):
    since = timezone.now() - COMPLETION_LINK_PERIOD
    return (
        RecipeCompletion.objects.filter(user=user, cancelled_at__isnull=True, created_at__gte=since)
        .select_related("recipe")
        .prefetch_related("earned_badges__badge")
        .only("user", "use_first_used_cnt", "created_at", "recipe__recipe_name")
        .order_by("-created_at", "-completion_id")
    )


# 사진 경로를 받은 순서대로 저장 (1번이 대표 사진)
def save_post_images(post, image_paths):
    images = []
    for order, path in enumerate(image_paths, start=1):
        images.append(PostImage(post=post, image_path=path, sort_order=order))
    PostImage.objects.bulk_create(images)


# 자랑 글 작성 (POST /posts/feed/brag/)
@transaction.atomic
def create_brag_post(user, content, image_paths, completion=None, badges=()):
    """
    - badges: 태그로 붙일 뱃지 (받은 기록 UserBadge 목록)
    - completion: 연결할 완료 기록 (없으면 None), 있으면 그 레시피도 함께 연결
    - 반환: 만든 글
    글·피드 정보·사진 중 하나라도 실패하면 모두 저장하지 않습니다.
    """

    recipe = None
    if completion is not None:
        # 요리 완료 취소(INV-07)와 동시에 와도 취소한 기록에는 연결하지 않게 잠근 뒤 다시 확인
        locked = RecipeCompletion.objects.select_for_update().get(pk=completion.pk)
        if locked.cancelled_at is not None:
            raise ConflictError("취소한 요리에는 글을 연결할 수 없어요")
        recipe = completion.recipe

    post = Post.objects.create(author=user, board=Post.Board.FEED, content=content)
    detail = FeedDetail.objects.create(
        post=post,
        feed_type=FeedDetail.FeedType.BRAG,
        completion=completion,
        recipe=recipe,
    )
    detail.badges.set(badges)
    save_post_images(post, image_paths)
    return post


# 내 글 하나 (수정·삭제용)
def get_my_post(user, post_id):
    """
    - 없는 글·삭제된 글은 404, 남의 글은 403
    """

    post = get_visible_post(user, post_id)
    if post.author != user:
        raise PermissionDenied("내가 쓴 글만 수정하거나 삭제할 수 있어요.")
    return post


# 글 수정 (PATCH /posts/{post_id}/)
@transaction.atomic
def update_post(post, content=None, image_paths=None, badge_codes=None):
    """
    - content, image_paths, badge_codes: 바꿀 값 (None이면 그대로)
    - badge_codes: 태그로 붙일 뱃지 전체 (BadgeCodesField가 받은 기록 UserBadge로 바꾼 것)
    - image_paths는 남길 사진까지 포함한 전체 목록 (순서도 이 목록대로 바뀜)

    빠진 사진의 파일은 지우지 않습니다. (쓰지 않는 이미지는 정리 배치로 삭제, API 명세 0.6)
    """

    # 같은 글을 동시에 수정해도 사진 순서가 겹치지 않게 글을 잠금
    locked = Post.objects.select_for_update().get(pk=post.pk)
    if content is not None:
        locked.content = content
    locked.save(update_fields=["content", "updated_at"])

    if image_paths is not None:
        locked.images.all().delete()
        save_post_images(locked, image_paths)

    if badge_codes is not None:
        locked.feed_detail.badges.set(badge_codes)


# 글 삭제 (DELETE /posts/{post_id}/, 행은 남기고 표시만)
def delete_post(post):
    post.is_deleted = True
    post.deleted_at = timezone.now()
    post.save(update_fields=["is_deleted", "deleted_at", "updated_at"])


# 좋아요 누르기 (POST /posts/{post_id}/reaction/, 이미 눌렀으면 그대로)
@transaction.atomic
def add_reaction(user, post):
    _, created = PostReaction.objects.get_or_create(post=post, user=user)
    if not created:
        return

    action = "좋아요를" if post.board == Post.Board.FEED else "관심을"
    create_notification(
        post.author,
        Notification.NotifType.REACTION,
        f"{user.nickname}님이 내 글에 {action} 눌렀어요",
        actor=user,
        target_type="post",
        target_id=post.post_id,
    )


# 좋아요 취소 (DELETE /posts/{post_id}/reaction/, 안 눌렀으면 그대로)
def remove_reaction(user, post):
    PostReaction.objects.filter(post=post, user=user).delete()


# 댓글 목록 (GET /posts/{post_id}/comments/)
def get_comment_tree(post):
    """
    - 반환: 최상위 댓글 목록 (오래된 순), 댓글마다 reply_list에 답글을 붙임
    삭제된 댓글도 자리를 남기려고 함께 돌려줍니다. 쿼리는 댓글 수와 상관없이 1번입니다.
    """

    top_comments = []
    replies_by_parent = {}
    for comment in post.comments.select_related("author"):
        if comment.parent_id is None:
            comment.reply_list = replies_by_parent.setdefault(comment.comment_id, [])
            top_comments.append(comment)
        else:
            replies_by_parent.setdefault(comment.parent_id, []).append(comment)
    return top_comments


# 댓글을 쓰거나 고칠 수 있는 글 확인
def check_commentable(user, post_id):
    """
    - 삭제된 글은 409 (API 명세), 없는 글은 404, 볼 권한이 없는 비공개 글은 403
    """

    if Post.objects.filter(post_id=post_id, is_deleted=True).exists():
        raise ConflictError("삭제된 게시글에는 댓글을 쓸 수 없어요.")
    return get_visible_post(user, post_id)


# 댓글·답글 작성 (POST /posts/{post_id}/comments/)
@transaction.atomic
def create_comment(user, post, content, parent_id=None):
    """
    - parent_id: 답글을 달 댓글 번호 (같은 글의 삭제되지 않은 최상위 댓글만, 아니면 400)
    """

    parent = None
    if parent_id is not None:
        parent = post.comments.filter(
            comment_id=parent_id, parent__isnull=True, is_deleted=False
        ).first()
        if parent is None:
            raise ValidationError({"parent_id": ["답글을 달 수 없는 댓글이에요."]})

    comment = Comment.objects.create(post=post, author=user, parent=parent, content=content)
    notify_comment(comment)
    return comment


# 댓글 알림 (부모 댓글 작성자에게 답글 알림, 글 작성자에게 댓글 알림)
def notify_comment(comment):
    """
    두 사람이 같으면 답글 알림만 보냅니다. (댓글 하나에 알림 두 개가 가지 않게)
    """

    post_author = comment.post.author
    recipients = [(post_author, Notification.NotifType.COMMENT, "내 글에 댓글을")]
    if comment.parent is not None:
        parent_author = comment.parent.author
        if parent_author == post_author:
            recipients = []
        recipients.append((parent_author, Notification.NotifType.REPLY, "내 댓글에 답글을"))

    for recipient, notif_type, action in recipients:
        create_notification(
            recipient,
            notif_type,
            f"{comment.author.nickname}님이 {action} 남겼어요",
            actor=comment.author,
            target_type="post",
            target_id=comment.post_id,
            extra_key=comment.comment_id,
        )


# 내 댓글 하나 (수정·삭제용)
def get_my_comment(user, comment_id):
    """
    - 없는 댓글·삭제된 댓글은 404, 남의 댓글은 403
    """

    comment = get_object_or_404(Comment.objects.select_related("author"), comment_id=comment_id)
    if comment.is_deleted:
        raise NotFound("삭제된 댓글이에요")
    if comment.author != user:
        raise PermissionDenied("내가 쓴 댓글만 수정하거나 삭제할 수 있어요.")
    return comment


# 댓글 수정 (PATCH /comments/{comment_id}/)
def update_comment(comment, content):
    comment.content = content
    comment.save(update_fields=["content", "updated_at"])


# 댓글 삭제 (DELETE /comments/{comment_id}/, 행은 남기고 표시만)
def delete_comment(comment):
    comment.is_deleted = True
    comment.save(update_fields=["is_deleted", "updated_at"])

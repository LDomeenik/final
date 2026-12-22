"""
나눔 게시판(COM-05·06) 조회·저장 로직입니다.
거래가 끝나면 연결된 재고를 없음 처리하고 점수를 반영합니다.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Case, F, Q, When
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.models import User
from common.exceptions import ConflictError
from inventory.models import InventoryEvent, InventoryItem
from notifications.models import Notification
from notifications.services import create_notification
from scores.models import ScoreRule
from scores.services import get_rule, record_score

from .models import Post, ShareDetail
from .services import get_posts, save_post_images, update_post

# 거래가 끝난 글을 목록 아래로 보내려고 정렬 시각에서 빼는 기간 (어떤 글보다도 오래되게)
DONE_SORT_SHIFT = timedelta(days=36500)


# 나눔 글 목록 (비공개 계정의 글도 모두에게 보임)
def get_shares(user, **filters):
    """
    - user: 보는 사람
    - filters: ShareDetail의 조건 (region, trade_status, share_type 중 고른 것)
    - 반환: 삭제되지 않은 나눔 글, sort_at을 붙임 (정렬은 SharePagination)

    커서 방식은 값 하나로 위치를 기억하므로, "완료 여부 → 최신순"을 시각 하나(sort_at)로 합칩니다.
    """

    posts = get_posts(user).filter(board=Post.Board.SHARE, is_deleted=False)
    for name, value in filters.items():
        posts = posts.filter(**{f"share_detail__{name}": value})

    return posts.annotate(
        sort_at=Case(
            When(
                share_detail__trade_status=ShareDetail.TradeStatus.DONE,
                then=F("created_at") - DONE_SORT_SHIFT,
            ),
            default=F("created_at"),
        )
    )


# 나눔 글에 연결할 재고 확인 (호출한 쪽의 트랜잭션이 끝날 때까지 잠금)
def lock_shareable_item(user, item_id):
    """
    - 내 재고가 아니면 404, 이미 처리됐거나 다른 나눔 글에 연결돼 있으면 409
    - 같은 재고로 동시에 글을 올려도 하나만 되도록 재고 행을 잠금
    """

    item = get_object_or_404(InventoryItem.objects.select_for_update(), item_id=item_id, user=user)
    if item.status != InventoryItem.Status.ACTIVE:
        raise ConflictError("이미 처리된 재료예요. 다른 재료를 골라 주세요.")

    in_progress = item.share_details.filter(post__is_deleted=False).exclude(
        trade_status=ShareDetail.TradeStatus.DONE
    )
    if in_progress.exists():
        raise ConflictError("이미 다른 나눔 글에 올린 재료예요.")
    return item


# 나눔 글 작성 (POST /posts/share/)
@transaction.atomic
def create_share(user, data):
    """
    - data: ShareCreateSerializer가 확인한 값
    - 반환: 만든 글
    글·나눔 정보·사진 중 하나라도 실패하면 모두 저장하지 않습니다.
    """

    item = None
    if data["item_id"] is not None:
        item = lock_shareable_item(user, data["item_id"])

    post = Post.objects.create(author=user, board=Post.Board.SHARE, content=data["content"])
    ShareDetail.objects.create(
        post=post,
        title=data["title"],
        share_type=data["share_type"],
        region=data["region_code"],
        item=item,
    )
    save_post_images(post, data["image_paths"])
    return post


# 나눔 글 수정 (PATCH /posts/{post_id}/, 보낸 값만 바꿈)
@transaction.atomic
def update_share(post, data):
    """
    거래 상태는 change_trade_status로만 바꾸고, 연결한 재고는 바꿀 수 없습니다.
    """

    update_post(post, data.get("content"), data.get("image_paths"))

    changes = {}
    if "title" in data:
        changes["title"] = data["title"]
    if "share_type" in data:
        changes["share_type"] = data["share_type"]
    if "region_code" in data:
        changes["region"] = data["region_code"]
    if changes:
        ShareDetail.objects.filter(post=post).update(**changes)


# 거래 상태 변경 (POST /posts/{post_id}/trade-status/)
@transaction.atomic
def change_trade_status(post, trade_status):
    """
    나눔중과 예약중은 서로 바꿀 수 있고, 완료한 뒤에는 바꿀 수 없습니다. (409)
    완료하면 연결된 재고가 아직 있을 때만 없음 처리하고 점수를 줍니다.

    - 반환: API 명세의 거래 상태 변경 응답 (score는 점수가 없으면 None)
    잠금 순서: 나눔 정보 → 재고 → 주간 점수
    """

    # 완료를 동시에 두 번 눌러도 점수가 한 번만 반영되게 잠금
    detail = get_object_or_404(ShareDetail.objects.select_for_update(), post=post)
    if detail.trade_status == ShareDetail.TradeStatus.DONE:
        raise ConflictError("거래가 끝난 글은 상태를 바꿀 수 없어요.")

    is_changed = detail.trade_status != trade_status
    detail.trade_status = trade_status
    if trade_status == ShareDetail.TradeStatus.DONE:
        detail.done_at = timezone.now()
    detail.save(update_fields=["trade_status", "done_at"])

    item = None
    score = None
    if detail.item_id is not None:
        item = InventoryItem.objects.select_for_update().get(pk=detail.item_id)
        is_active = item.status == InventoryItem.Status.ACTIVE
        if trade_status == ShareDetail.TradeStatus.DONE and is_active:
            score = finish_shared_item(item)

    if is_changed:
        notify_trade_status(post, detail)

    return {
        "trade_status": detail.trade_status,
        "item_status": item.status if item else None,
        "score": score,
        "badges_earned": [],  # 뱃지는 SCR-03 (P1)
    }


# 거래 상태 알림 (이 글에 관심이나 댓글을 남긴 사용자에게, 상태마다 한 번씩)
def notify_trade_status(post, detail):
    interested = Q(post_reactions__post=post) | Q(comments__post=post, comments__is_deleted=False)
    for user in User.objects.filter(interested).distinct():
        create_notification(
            user,
            Notification.NotifType.TRADE_STATUS,
            f"'{detail.title}' 글이 {detail.get_trade_status_display()} 상태로 바뀌었어요",
            actor=post.author,
            target_type="post",
            target_id=post.post_id,
            extra_key=detail.trade_status,
        )


# 나눔 완료한 재고 없음 처리와 점수 (잠근 재고를 받음)
def finish_shared_item(item):
    today = timezone.localdate()
    item.status = InventoryItem.Status.SHARED
    item.save(update_fields=["status", "updated_at"])
    event = InventoryEvent.objects.create(
        item=item, event_type=InventoryEvent.EventType.SHARED, effective_date=today
    )

    code = ScoreRule.Code.SHARED_DONE
    reason = f"{item.ingredient.ingredient_name} 나눔 완료"
    return record_score(
        item.user,
        code,
        get_rule(code).points,
        reason,
        item=item,
        inventory_event=event,
        today=today,
    )

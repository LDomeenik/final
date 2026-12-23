"""
요리 완료 취소(INV-07) 로직입니다.
그 요리로 바뀐 재료·점수·뱃지를 되돌리고, 그 요리로 쓴 자랑 글을 삭제합니다.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Max, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound

from common.exceptions import ConflictError, RevertNotAllowed
from community.models import Post
from community.services import delete_post
from inventory.models import InventoryEvent, InventoryItem
from inventory.services import REVERT_HOURS, calculate_revertible_until
from scores.badge_services import revoke_badges, summarize_awarded
from scores.models import ScoreEvent, WeeklyScore
from scores.services import get_week_start, no_score, reverse_score_events

from .completion_services import get_completion_score_events
from .models import RecipeCompletion


# 지금 취소할 수 있는 요리 완료 (마이페이지 "최근 완료한 요리", 최신순)
def get_cancellable_completions(user, now=None):
    """
    - 반환: [RecipeCompletion, ...] revertible_until(취소할 수 있는 마지막 시각)이 붙어 있음
    """

    now = now or timezone.now()
    completions = RecipeCompletion.objects.filter(
        user=user,
        cancelled_at__isnull=True,
        created_at__gt=now - timedelta(hours=REVERT_HOURS),
    ).select_related("recipe")

    results = []
    for completion in completions.order_by("-created_at", "-completion_id"):
        completion.revertible_until = calculate_revertible_until(completion.created_at)
        if now < completion.revertible_until:
            results.append(completion)
    return results


# 이 요리로 다 쓴 재료를 원래대로 (같은 행이 원래 넣은 날짜 그대로 돌아옴)
def restore_items(completion):
    """
    - 반환: 되돌린 재고 목록 [InventoryItem, ...] item_id 순
    """

    events = {
        event.item_id: event for event in InventoryEvent.objects.filter(completion=completion)
    }

    # 재고 행을 item_id 순으로 잠근 뒤 검사 (칩 되돌리기와 같은 순서)
    items = list(
        InventoryItem.objects.select_for_update(of=("self",))
        .filter(item_id__in=events)
        .select_related("ingredient__group")
        .order_by("item_id")
    )
    latest_event_ids = dict(
        InventoryEvent.objects.filter(item_id__in=events)
        .values("item_id")
        .annotate(latest=Max("event_id"))
        .values_list("item_id", "latest")
    )

    for item in items:
        event = events[item.item_id]
        is_latest = latest_event_ids[item.item_id] == event.event_id
        if item.status != InventoryItem.Status.USED_UP or not is_latest:
            raise RevertNotAllowed("이 요리에 쓴 재료가 이후에 바뀌어서 취소할 수 없어요.")

        item.status = InventoryItem.Status.ACTIVE
        item.save(update_fields=["status", "updated_at"])
        InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.REVERTED,
            reverted_event=event,
            effective_date=event.effective_date,
        )
    return items


# 같은 날 다른 요리가 남아 있으면 하루 한 번 받는 요리 완료 점수를 그 요리로 옮김
def keep_cooked_score(completion, completed_date):
    """
    점수는 그대로 두고 출처만 바꿉니다. (그날 요리한 사실은 바뀌지 않으므로 빼지 않음)
    """
    other = (
        RecipeCompletion.objects.filter(
            user_id=completion.user_id,
            cancelled_at__isnull=True,
            created_at__date=completed_date,
        )
        .order_by("created_at")
        .first()
    )
    if other is not None:
        ScoreEvent.objects.filter(completion=completion, reverted_score_event__isnull=True).update(
            completion=other
        )


# 요리 완료 취소 (하나의 트랜잭션, 하나라도 안 되면 전부 그대로)
@transaction.atomic
def cancel_completion(user, completion_id, delete_posts=False, now=None):
    """
    잠금 순서: 완료 기록 → 재고 행 → 주간 점수 행 (요리 완료와 같은 순서)

    - user: 사용자 (User)
    - completion_id: 취소할 완료 기록 번호
    - delete_posts: 연결한 자랑 글이 삭제되는 것을 확인했는지 (글이 있는데 False면 409)
    - now: 기준 시각 (None이면 지금, 테스트용)
    - 반환: API 명세 /recipe-completions/{id}/revert/ 응답 형식의 dict
    """

    now = now or timezone.now()
    completion = (
        RecipeCompletion.objects.select_for_update(of=("self",))
        .select_related("recipe")
        .filter(completion_id=completion_id, user=user)
        .first()
    )
    if completion is None:
        raise NotFound("요리 완료 기록을 찾을 수 없어요.")
    if completion.cancelled_at is not None:
        raise RevertNotAllowed("이미 취소한 요리예요.")
    revertible_until = calculate_revertible_until(completion.created_at)
    if now >= revertible_until:
        raise RevertNotAllowed("취소할 수 있는 시간이 지났어요.")

    # 연결한 자랑 글: 확인하지 않았으면 여기서 멈춤 (경고를 보는 사이에 글을 쓴 경우 포함)
    posts = list(
        Post.objects.filter(feed_detail__completion=completion, is_deleted=False).annotate(
            like_cnt=Count("reactions", distinct=True),
            comment_cnt=Count("comments", filter=Q(comments__is_deleted=False), distinct=True),
        )
    )
    if posts and not delete_posts:
        raise ConflictError("이 요리로 쓴 자랑 글이 있어요. 함께 삭제되는지 확인해 주세요.")

    # 뱃지를 다시 판정할 때 이 요리가 세어지지 않게 먼저 표시
    completion.cancelled_at = now
    completion.save(update_fields=["cancelled_at"])

    items = restore_items(completion)

    # 점수와 뱃지 (주간 점수 행이 없으면 받은 점수도 없음 → 행을 새로 만들지 않음)
    completed_date = timezone.localdate(completion.created_at)
    weekly = (
        WeeklyScore.objects.select_for_update()
        .filter(user=user, week_start=get_week_start(completed_date))
        .first()
    )
    cook_delta, delta, badges = 0, 0, []
    if weekly is not None:
        if weekly.is_finalized:
            raise RevertNotAllowed("점수가 확정된 주의 요리는 취소할 수 없어요.")
        before = weekly.current_score
        keep_cooked_score(completion, completed_date)
        events = get_completion_score_events(completion).filter(reverted_score_event__isnull=True)
        cook_delta = reverse_score_events(weekly, list(events))
        badges = revoke_badges(user, get_week_start(completed_date), weekly)
        delta = weekly.current_score - before
    else:
        # 점수 집계 시간에 한 요리처럼 점수는 없어도 뱃지는 받았을 수 있음
        badges = revoke_badges(user, get_week_start(completed_date), None)

    post_rows = []
    for post in posts:
        post_rows.append(
            {
                "post_id": post.post_id,
                "content_preview": post.content[:40],
                "like_cnt": post.like_cnt,
                "comment_cnt": post.comment_cnt,
            }
        )
        delete_post(post)

    item_rows = []
    for item in items:
        row = {
            "item_id": item.item_id,
            "group_id": item.ingredient.group_id,
            "ingredient_name": item.ingredient.ingredient_name,
            "purchase_date": item.purchase_date.isoformat(),
        }
        item_rows.append(row)

    score = no_score(user, "요리 완료 취소", completed_date)  # 취소한 뒤의 점수
    score["delta"] = delta
    score["cook_delta"] = cook_delta
    return {
        "completion_id": completion.completion_id,
        "recipe_id": completion.recipe_id,
        "recipe_name": completion.recipe.recipe_name,
        "restored_items": item_rows,
        "score": score,
        "badges_revoked": summarize_awarded(badges),
        "deleted_posts": post_rows,
        "revertible_until": revertible_until,
    }


# 취소하면 무엇이 바뀌는지 미리 보기 (저장하지 않음)
def preview_cancel(user, completion_id):
    """
    실제 취소를 그대로 해 본 뒤 전부 되돌립니다(rollback).
    뱃지 회수처럼 계산이 얽힌 결과도 경고 창의 내용과 실제 결과가 어긋나지 않습니다.
    """

    with transaction.atomic():
        result = cancel_completion(user, completion_id, delete_posts=True)
        transaction.set_rollback(True)
    return result

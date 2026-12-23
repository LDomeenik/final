"""
요리 완료(REC-05) 계산·저장 로직입니다.
완료 확인 화면 데이터, 완료 처리(재고 차감·점수), 이번 주 요리한 날 진행을 맡습니다.
"""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Min, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from common.exceptions import ConflictError
from ingredients.models import SEASONING_CATEGORY
from inventory.models import InventoryEvent, InventoryItem
from inventory.services import (
    LOT_USE_ORDER,
    calculate_revertible_until,
    get_use_first_group_ids,
    use_oldest_item,
)
from scores.models import Badge, ScoreEvent
from scores.services import (
    SETTLING_REASON,
    apply_judgement,
    get_week_start,
    is_settling,
    judge_completion_use,
    no_score,
    score_cooked,
)

from .models import RecipeCompletion

# 이번 주 요리한 날 목표 (뱃지 "이번 주 요리한 날 N/4일", 뱃지의 조건 값이 없을 때)
COOKED_DAYS_TARGET = 4


# 이번 주 요리한 날 목표 (뱃지 조건 값과 같게)
def get_cooked_days_target():
    badge = Badge.objects.filter(code=Badge.Code.WEEKLY_COOKED_DAYS).first()
    return badge.params.get("days", COOKED_DAYS_TARGET) if badge else COOKED_DAYS_TARGET


# 완료 확인 화면 데이터 (레시피 재료 중 내 재료 그룹만)
def get_completion_preview(user, recipe):
    """
    레시피 재료 중 보관 중인 내 재료가 있는 그룹만, 그룹마다 한 줄로 돌려줍니다.

    - user: 사용자 (User)
    - recipe: 레시피 (Recipe, ingredients를 미리 불러온 것)
    - 반환: [{recipe_ingredient, group, oldest_purchase_date, lot_cnt, is_seasoning}, ...]
            레시피 재료 순서 (같은 그룹이 두 번 나오면 첫 재료만)
    """

    # 그룹별 내 active 건수와 다 씀 처리될 건의 넣은 날짜 (얼리지 않은 건 먼저, 쿼리 1번)
    stock = {
        row["ingredient__group_id"]: row
        for row in InventoryItem.objects.filter(user=user, status=InventoryItem.Status.ACTIVE)
        .values("ingredient__group_id")
        .annotate(
            lot_cnt=Count("item_id"),
            oldest=Coalesce(Min("purchase_date", filter=Q(is_frozen=False)), Min("purchase_date")),
        )
        .order_by()
    }

    rows = []
    seen_group_ids = set()
    for recipe_ingredient in recipe.ingredients.all():
        group = recipe_ingredient.group
        if group is None or group.group_id not in stock or group.group_id in seen_group_ids:
            continue
        seen_group_ids.add(group.group_id)
        rows.append(
            {
                "recipe_ingredient": recipe_ingredient,
                "group": group,
                "oldest_purchase_date": stock[group.group_id]["oldest"],
                "lot_cnt": stock[group.group_id]["lot_cnt"],
                "is_seasoning": group.category == SEASONING_CATEGORY,
            }
        )
    return rows


# 이번 주 요리한 날 수 (하루 여러 번 요리해도 1일)
def count_cooked_days(user, today=None):
    """
    - user: 사용자 (User)
    - today: 기준 날짜 (None이면 오늘)
    - 반환: 이번 주(월요일 시작) 완료 기록이 있는 날짜 수 (int)
    """

    today = today or timezone.localdate()
    week_start = get_week_start(today)
    created_times = RecipeCompletion.objects.filter(
        user=user,
        cancelled_at__isnull=True,
        created_at__date__gte=week_start,
        created_at__date__lt=week_start + timedelta(days=7),
    ).values_list("created_at", flat=True)
    return len({timezone.localdate(created_at) for created_at in created_times})


# 요리 완료 처리 (하나의 트랜잭션, 같은 request_key면 처음 기록을 돌려줌)
@transaction.atomic
def complete_recipe(user, recipe, group_ids, request_key, today=None, impression=None):
    """
    다 쓴 재료 그룹마다 한 건(LOT_USE_ORDER 순)을 없음 처리(consumed)하고 점수를 반영합니다.

    - user: 사용자 (User)
    - recipe: 완료한 레시피 (Recipe, 활성)
    - group_ids: 다 쓴 재료 그룹 ID 목록 (중복 없음, 비어 있으면 완료 기록만)
    - request_key: 중복 제출 방지 키 (UUID)
    - today: 처리 날짜 (None이면 오늘, 테스트용)
    - impression: 추천에서 들어온 경우 그 추천 노출 (find_impression으로 확인한 것, 아니면 None)
    - 반환: (완료 기록, 처음 만든 요청인지 bool)
    """

    today = today or timezone.localdate()

    # 같은 키로 이미 완료했으면 그대로 (다른 사람의 키면 거부)
    existing = RecipeCompletion.objects.filter(request_key=request_key).first()
    if existing:
        return check_reusable(existing, user), False

    # 완료 기록부터 만들어 키를 선점 (동시에 같은 키가 오면 뒤 요청은 유니크 제약에서 막힘)
    try:
        with transaction.atomic():
            completion = RecipeCompletion.objects.create(
                user=user, recipe=recipe, request_key=request_key, impression=impression
            )
    except IntegrityError:
        existing = RecipeCompletion.objects.get(request_key=request_key)
        return check_reusable(existing, user), False

    if not group_ids:
        score_cooked(user, completion, today)
        return completion, True

    # 그룹 검사: 양념은 체크 불가(400), 내 재고가 한 번도 없던 그룹은 404
    items = InventoryItem.objects.filter(user=user, ingredient__group_id__in=group_ids)
    seasoning = items.filter(ingredient__group__category=SEASONING_CATEGORY)
    if seasoning.exists():
        raise ValidationError({"used_up_group_ids": "양념은 다 쓴 재료로 체크할 수 없어요."})
    known_group_ids = set(items.values_list("ingredient__group_id", flat=True))
    if known_group_ids != set(group_ids):
        raise NotFound("내 재료에 없는 재료가 있어요.")

    # 처리할 건(그룹마다 먼저 쓸 active 건, 얼리지 않은 건 먼저)을 item_id 순으로 먼저 잠금
    target_ids = []
    for group_id in group_ids:
        target_id = (
            InventoryItem.objects.filter(
                user=user, status=InventoryItem.Status.ACTIVE, ingredient__group_id=group_id
            )
            .order_by(*LOT_USE_ORDER)
            .values_list("item_id", flat=True)
            .first()
        )
        if target_id is None:
            raise ConflictError("재고가 바뀌었어요. 다시 확인해 주세요.")
        target_ids.append(target_id)
    locked = list(
        InventoryItem.objects.select_for_update(of=("self",))
        .filter(item_id__in=target_ids, status=InventoryItem.Status.ACTIVE)
        .order_by("item_id")
    )
    if len(locked) != len(target_ids):
        raise ConflictError("재고가 바뀌었어요. 다시 확인해 주세요.")

    # 먼저 쓸 재료는 잠금 직후, 처리 전에 한 번만 (체크 순서와 무관)
    use_first_group_ids = get_use_first_group_ids(user, today)

    score_cooked(user, completion, today)

    # 그룹마다 가장 오래된 건 다 씀(consumed) + 점수 (잠금 순서: 재고 행 → 점수 행)
    use_first_used_cnt = 0
    for item in sorted(locked, key=lambda row: row.item_id):
        group = item.ingredient.group
        _, event, _ = use_oldest_item(
            user,
            group,
            event_type=InventoryEvent.EventType.CONSUMED,
            today=today,
            completion=completion,
        )
        is_use_first = group.group_id in use_first_group_ids
        if is_use_first:
            use_first_used_cnt += 1
        judgement = judge_completion_use(event.item, is_use_first, today)
        apply_judgement(user, judgement, item=event.item, inventory_event=event, today=today)

    completion.use_first_used_cnt = use_first_used_cnt
    completion.save(update_fields=["use_first_used_cnt"])
    return completion, True


# 같은 키의 기록을 그대로 돌려줘도 되는지 확인 (남의 키이거나 취소한 완료면 409)
def check_reusable(completion, user):
    if completion.user_id != user.id:
        raise ConflictError("이미 사용된 요청이에요. 화면을 새로 열어 주세요.")
    if completion.cancelled_at is not None:
        raise ConflictError("취소한 요리예요. 화면을 새로 열어 주세요.")
    return completion


# 이 완료로 생긴 점수 기록 (요리 완료 점수와 다 쓴 재료 점수)
def get_completion_score_events(completion):
    return ScoreEvent.objects.filter(
        Q(completion=completion) | Q(inventory_event__completion=completion)
    )


# 완료 결과 응답 (처음 요청·같은 키 재요청 모두 DB 기록으로 만듦)
def build_completion_result(completion, badges_earned=(), today=None):
    """
    - completion: 완료 기록 (RecipeCompletion)
    - badges_earned: 이 완료로 받은 뱃지 (summarize_awarded 결과, 같은 키 재요청이면 비어 있음)
    - 반환: API 명세 POST /recipe-completions/ 응답 형식의 dict
    """

    today = today or timezone.localdate()
    user = completion.user

    # 이 완료로 다 쓴 건 (consumed 이벤트)
    events = list(
        InventoryEvent.objects.filter(completion=completion)
        .select_related("item__ingredient__group")
        .order_by("item_id")
    )
    consumed = []
    for event in events:
        group = event.item.ingredient.group
        remaining = InventoryItem.objects.filter(
            user=user, status=InventoryItem.Status.ACTIVE, ingredient__group=group
        ).count()
        consumed.append(
            {
                "event_id": event.event_id,
                "item_id": event.item_id,
                "group_id": group.group_id,
                "ingredient_name": event.item.ingredient.ingredient_name,
                "item_status": event.item.status,
                "remaining_lot_cnt": remaining,
            }
        )

    # 이 완료로 생긴 점수 합계 (요리 완료 점수 + 재료마다 기록한 점수)
    score_events = get_completion_score_events(completion)
    delta = score_events.aggregate(total=Sum("delta"))["total"] or 0
    message = build_completion_message(completion.use_first_used_cnt, len(consumed))
    score = no_score(user, message, today)  # 현재 점수
    score["delta"] = delta
    score["capped"] = score_events.filter(reason_text__contains="상한").exists()
    if delta == 0 and is_settling(completion.created_at):
        score["reason"] = SETTLING_REASON

    return {
        "completion_id": completion.completion_id,
        "recipe_id": completion.recipe_id,
        "use_first_used_cnt": completion.use_first_used_cnt,
        "message": message,
        "consumed": consumed,
        "score": score,
        "is_settling": is_settling(completion.created_at),
        "badges_earned": list(badges_earned),
        "challenge": {
            "cooked_days": count_cooked_days(user, today),
            "target_days": get_cooked_days_target(),
        },
        "revertible_until": calculate_revertible_until(completion.created_at),
    }


# 결과 문구: "먼저 쓸 재료 1개 소진" / "재료 2개 다 씀" / "요리 완료"
def build_completion_message(use_first_used_cnt, consumed_cnt):
    if use_first_used_cnt:
        return f"먼저 쓸 재료 {use_first_used_cnt}개 소진"
    if consumed_cnt:
        return f"재료 {consumed_cnt}개 다 씀"
    return "요리 완료"

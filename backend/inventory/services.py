"""
재고 관련 계산·저장 로직을 모아 둔 파일입니다.
뷰와 시리얼라이저는 이 함수들을 불러서 사용합니다.
"""

import math
from datetime import datetime, time, timedelta

from django.db import transaction
from django.db.models import Max, Min, Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone

from ingredients.models import SEASONING_CATEGORY, Ingredient, IngredientGroup
from scores.models import ScoreRule

from .models import InventoryEvent, InventoryItem


# 보관 위치별 기준 일수
def get_storage_days(ingredient, storage):
    """
    보관 위치에 맞는 기준 일수를 돌려줍니다.

    - ingredient: 표준 재료 (Ingredient)
    - storage: 보관 위치 (fridge / freezer / room)
    - 반환: 일수 (int), 그 위치에 보관할 수 없으면 None
    """

    days_by_storage = {
        Ingredient.Storage.FRIDGE: ingredient.fridge_days,
        Ingredient.Storage.FREEZER: ingredient.freezer_days,
        Ingredient.Storage.ROOM: ingredient.room_days,
    }

    return days_by_storage[storage]


# 보관 가능한 위치 목록
def get_available_storages(ingredient):
    """
    기준 일수가 있는(보관할 수 있는) 위치만 돌려줍니다.

    - ingredient: 표준 재료 (Ingredient)
    - 반환: 보관 위치 목록 (예: ["fridge", "room"])
    """

    return [
        storage
        for storage in Ingredient.Storage.values
        if get_storage_days(ingredient, storage) is not None
    ]


# 재고 등록 (재료 직접 추가, 이후 캡처 확정·빈 칩 다시 추가에서도 재사용)
@transaction.atomic
def create_inventory_items(user, items):
    """
    검증이 끝난 재료 목록을 재고로 저장하고, 건마다 created 이벤트를 기록합니다.
    한 건이라도 실패하면 전체를 저장하지 않습니다 (하나의 트랜잭션).

    - user: 재고 주인 (User)
    - items: serializer가 정리한 목록 [{ingredient, purchase_date, (capture_item)}]
    - 반환: 만든 재고 목록 (list[InventoryItem])
    """

    # 오늘 날짜는 한 번만 구해 모든 건에 같이 씀 (자정에 걸쳐도 날짜가 섞이지 않게)
    today = timezone.localdate()
    created_items = []

    for data in items:
        item = InventoryItem.objects.create(
            user=user,
            ingredient=data["ingredient"],
            capture_item=data.get("capture_item"),  # 직접 추가는 None
            purchase_date=data["purchase_date"],
        )

        # created 이벤트 (되돌리기·등록 취소의 기준)
        InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.CREATED,
            effective_date=today,
        )

        created_items.append(item)

    return created_items


# 내 재료 조회 대상 (로그인한 사용자의 보관 중인 재고, 응답에 쓸 재료·그룹 함께 조회)
def get_active_items(user):
    """
    로그인한 사용자의 보관 중인 재고와 응답에 쓸 재료·그룹을 함께 조회합니다.

    - user: 재고 주인 (User)
    - 반환: 넣은 날짜 오래된 순 → 그룹명 → item_id 순 쿼리셋 (QuerySet[InventoryItem])
    """

    return (
        InventoryItem.objects.filter(user=user, status=InventoryItem.Status.ACTIVE)
        .select_related("ingredient__group")
        .order_by("purchase_date", "ingredient__group__group_name", "item_id")
    )


# 빈 칩 기준: 최근 며칠 안에 다 쓴 재료 그룹 (기능 명세 INV-04)
RECENTLY_USED_DAYS = 14

# 없음 처리 이벤트 (요리 완료 / 1건 다 씀 / 칩 끄기, turned_off는 #52에서 선택지에 추가)
FINISH_EVENT_TYPES = [
    InventoryEvent.EventType.CONSUMED,
    InventoryEvent.EventType.USED_UP,
    "turned_off",
]


# 빈 칩 (지금 active 건이 없고 최근 14일 안에 없음 처리된 재료 그룹)
def get_recently_used_groups(user, today=None):
    """
    지금 보관 중인 건이 없고, 최근 14일 안에 마지막 건이 없음 처리된 재료 그룹을 조회합니다.

    - user: 재고 주인 (User)
    - today: 기준 날짜 (None이면 오늘, 테스트용)
    - 반환: 마지막 처리 시각 최신순 쿼리셋 (QuerySet[IngredientGroup], last_used_at 포함)
    """

    today = today or timezone.localdate()
    since = today - timedelta(days=RECENTLY_USED_DAYS - 1)  # 오늘 포함 14일 (12-21이면 12-08부터)

    # 지금 보관 중인 건이 있는 그룹 (빈 칩이 아니라 일반 칩으로 보임)
    active_group_ids = InventoryItem.objects.filter(
        user=user, status=InventoryItem.Status.ACTIVE
    ).values("ingredient__group_id")

    # 한 filter() 안에 조건을 모아야 같은 이벤트 행에 모든 조건이 걸리고, Max도 그 행들로 계산됨
    return (
        IngredientGroup.objects.filter(
            ingredients__inventory_items__user=user,
            ingredients__inventory_items__events__event_type__in=FINISH_EVENT_TYPES,
            ingredients__inventory_items__events__effective_date__gte=since,
        )
        .exclude(group_id__in=active_group_ids)
        .annotate(last_used_at=Max("ingredients__inventory_items__events__created_at"))
        .order_by("-last_used_at", "group_name")
    )


# 재고 상세 조회 (내 재고만, 재료·그룹·이벤트 함께 조회)
def get_user_item(user, item_id):
    """
    로그인한 사용자의 재고 한 건을 상세 응답에 필요한 데이터와 함께 조회합니다.
    상태(active 여부)와 상관없이 조회하고, 없거나 다른 사용자의 재고면 404입니다.

    - user: 재고 주인 (User)
    - item_id: 재고 ID
    - 반환: 재고 (InventoryItem, events는 최신순으로 미리 불러옴)
    """
    queryset = InventoryItem.objects.select_related("ingredient__group").prefetch_related(
        Prefetch("events", queryset=InventoryEvent.objects.order_by("-created_at", "-event_id"))
    )
    return get_object_or_404(queryset, pk=item_id, user=user)


# 등록 취소 가능 여부 (INV-07: 등록 이후 다른 처리가 없는 재고만)
def is_cancelable(item):
    """
    등록(created) 이후 다른 처리가 없는 보관 중 재고인지 확인합니다.
    이벤트가 created 하나 뿐이면 등록 후 아무 처리도 하지 않은 상태입니다.

    - item: 재고 (get_user_item()으로 이벤트를 미리 불러온 것)
    - 반환: bool
    """

    return item.status == InventoryItem.Status.ACTIVE and len(item.events.all()) == 1


# 처리 취소 가능 시각 (INV-07: 24시간 이내 + 처리한 주가 확정되기 전)
REVERT_HOURS = 24
WEEK_FINALIZE_TIME = time(0, 30)  # 월요일 주간 점수 확정 배치 시각


def calculate_revertible_until(processed_at):
    """
    처리 취소가 가능한 마지막 시각을 계산합니다.
    = MIN(처리 + 24시간, 처리한 주의 다음 월요일 00:30) (한국 시간)

    - processed_at: 처리 시각 (aware datetime)
    - 반환: 한국 시간 aware datetime (초 단위)
    """
    local = timezone.localtime(processed_at)
    next_monday = local.date() + timedelta(days=7 - local.weekday())
    week_deadline = datetime.combine(next_monday, WEEK_FINALIZE_TIME, tzinfo=local.tzinfo)

    until = min(local + timedelta(hours=REVERT_HOURS), week_deadline)
    return until.replace(microsecond=0)


# ---------- v2 공통 함수: 보유·먼저 쓸 재료 (REC-01·03·04에서 사용) ----------


# 보유 재료 그룹 (내 재료 N/M, 보유 여부 표시)
def get_owned_group_ids(user):
    """
    active 재고가 1건 이상 있는 재료 그룹 ID를 반환합니다. (양념 포함)

    - user: 재고 주인 (User)
    - 반환: 재료 그룹 ID 집합 (set[int])
    """

    return set(
        InventoryItem.objects.filter(user=user, status=InventoryItem.Status.ACTIVE)
        .values_list("ingredient__group_id", flat=True)
        .distinct()
    )


# 먼저 쓸 재료 규칙 (DB 없는 순수 함수)
def select_use_first(group_dates, ratio=0.3):
    """
    그룹별 가장 오래된 넣은 날짜로 먼저 쓸 재료 그룹을 고릅니다. (양념은 호출 전에 제외)

    - group_dates: {group_id: 가장 오래된 넣은 날짜} (dict[int, date])
    - ratio: 상위 비율 (score_rule expiring_used의 use_first_ratio)
    - 반환: 먼저 쓸 재료 그룹 ID 집합 (set[int])
    """

    if not group_dates:
        return set()

    # 칩이 2개 이상인데 모두 같은 날이면 없음 (칩 1개는 그대로 먼저 쓸 재료)
    if len(group_dates) > 1 and len(set(group_dates.values())) == 1:
        return set()

    # 뽑을 수: 상위 비율 올림, 최소 1개
    count = max(1, math.ceil(len(group_dates) * ratio))
    dates = sorted(group_dates.values())  # 오래된 날짜가 앞
    boundary = dates[count - 1]

    # 경계 날짜가 다음 칸에도 있으면 경계 날짜는 통째로 뺌
    if count < len(dates) and dates[count] == boundary:
        selected = {group_id for group_id, day in group_dates.items() if day < boundary}
    else:
        selected = {group_id for group_id, day in group_dates.items() if day <= boundary}

    # 0개가 되면 가장 오래된 날짜 묶음은 넣음
    if not selected:
        selected = {group_id for group_id, day in group_dates.items() if day == dates[0]}

    return selected


# 먼저 쓸 재료 비율 기본값 (점수 규칙 params에 use_first_ratio가 없을 때)
DEFAULT_USE_FIRST_RATIO = 0.3


# 먼저 쓸 재료 비율 (Admin에서 조정, ADM-04)
def get_use_first_ratio():
    """
    점수 규칙 expiring_used의 params.use_first_ratio를 반환합니다. (없으면 기본값 0.3)

    - 반환: 상위 비율 (float)
    """

    params = (
        ScoreRule.objects.filter(code=ScoreRule.Code.EXPIRING_USED)
        .values_list("params", flat=True)
        .first()
    )
    return (params or {}).get("use_first_ratio", DEFAULT_USE_FIRST_RATIO)


# 먼저 쓸 재료 그룹 (추천·요리 완료 점수에서 같은 결과를 써야 함)
def get_use_first_group_ids(user, today=None):
    """
    먼저 쓸 재료 그룹 ID를 반환합니다. (양념 제외, 없으면 빈 set)

    - user: 재고 주인 (User)
    - today: 기준 날짜 (지금 규칙은 날짜 순서만 보므로 쓰지 않음, 함수 형식 유지용)
    - 반환: 재료 그룹 ID 집합 (set[int])
    """

    # 그룹별 active 건 중 가장 오래된 넣은 날짜
    rows = (
        InventoryItem.objects.filter(user=user, status=InventoryItem.Status.ACTIVE)
        .exclude(ingredient__group__category=SEASONING_CATEGORY)
        .values("ingredient__group_id")
        .annotate(oldest=Min("purchase_date"))
        .order_by()
    )
    group_dates = {row["ingredient__group_id"]: row["oldest"] for row in rows}
    return select_use_first(group_dates, get_use_first_ratio())

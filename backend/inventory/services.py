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
from rest_framework.exceptions import NotFound

from common.exceptions import ConflictError, RevertNotAllowed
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


# 그룹의 대표 표준 재료 (그룹과 같은 이름, 없으면 ID가 가장 작은 재료)
def get_representative_ingredient(group):
    """
    group_id로 추가할 때 저장할 표준 재료를 고릅니다. (API 명세 INV-03 group_id)

    - group: 재료 그룹 (IngredientGroup)
    - 반환: 표준 재료 (Ingredient), 그룹에 재료가 없으면 None
    """

    ingredients = Ingredient.objects.filter(group=group).select_related("group")
    return (
        ingredients.filter(ingredient_name=group.group_name).first()
        or ingredients.order_by("ingredient_id").first()
    )


# 재고 등록 (재료 직접 추가, 이후 캡처 확정·빈 칩 다시 추가에서도 재사용)
@transaction.atomic
def create_inventory_items(user, items):
    """
    검증이 끝난 재료 목록을 재고로 저장하고, 건마다 created 이벤트를 기록합니다.
    한 건이라도 실패하면 전체를 저장하지 않습니다 (하나의 트랜잭션).

    - user: 재고 주인 (User)
    - items: serializer가 정리한 목록 [{ingredient, purchase_date, (capture_item), (is_frozen)}]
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
            is_frozen=data.get("is_frozen", False),  # 직접 추가는 얼리지 않은 재료로 시작
        )

        # created 이벤트 (되돌리기·등록 취소의 기준)
        event = InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.CREATED,
            effective_date=today,
        )
        item.created_event_id = event.event_id  # 응답의 event_id (빈 칩 추가 되돌리기용)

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


# 나눔 중인 재고 (거래가 끝나지 않은 나눔 글에 연결된 재고)
def get_sharing_item_ids(user):
    """
    - user: 재고 주인 (User)
    - 반환: 재고 ID 집합 (set[int])
    """

    items = InventoryItem.objects.filter(
        user=user,
        share_details__trade_status__in=["open", "reserved"],
        share_details__post__is_deleted=False,
    )
    return set(items.values_list("item_id", flat=True))


# 빈 칩 기준: 최근 며칠 안에 다 쓴 재료 그룹 (기능 명세 INV-04)
RECENTLY_USED_DAYS = 14

# 없음 처리 이벤트 (요리 완료 / 1건 다 씀 / 칩 끄기)
FINISH_EVENT_TYPES = [
    InventoryEvent.EventType.CONSUMED,
    InventoryEvent.EventType.USED_UP,
    InventoryEvent.EventType.TURNED_OFF,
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


# ---------- 칩 처리: 칩 끄기·1건 다 씀·되돌리기 (INV-06) ----------


# 칩 처리 되돌리기 가능 시각 (점수 없는 처리: 처리 + 24시간, INV-06)
def calculate_chip_revertible_until(processed_at):
    """
    - processed_at: 처리 시각 (aware datetime)
    - 반환: 한국 시간 aware datetime (초 단위)
    """
    local = timezone.localtime(processed_at)
    return (local + timedelta(hours=REVERT_HOURS)).replace(microsecond=0)


# 칩 끄기 (그 그룹의 내 active 건 전부 없음 처리, 점수 없음)
@transaction.atomic
def turn_off_group(user, group, today=None):
    """
    재료 그룹의 보관 중인 건을 모두 없음 처리하고 건마다 turned_off 이벤트를 기록합니다.

    - user: 재고 주인 (User)
    - group: 재료 그룹 (IngredientGroup)
    - today: 처리 날짜 (None이면 오늘, 테스트용)
    - 반환: [(재고, 이벤트), ...] item_id 순
    """

    today = today or timezone.localdate()

    # item_id 순으로 잠금 (같은 그룹을 동시에 끄면 뒤 요청은 앞 요청이 끝난 뒤 빈 목록을 받음)
    items = list(
        InventoryItem.objects.select_for_update(of=("self",))
        .filter(user=user, status=InventoryItem.Status.ACTIVE, ingredient__group=group)
        .order_by("item_id")
    )
    if not items:
        raise ConflictError("이미 처리된 재료예요.")

    results = []
    for item in items:
        item.status = InventoryItem.Status.USED_UP
        item.save(update_fields=["status", "updated_at"])
        event = InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.TURNED_OFF,
            effective_date=today,
        )
        results.append((item, event))

    return results


# 여러 건 중 먼저 쓸 순서: 얼리지 않은 건 → 넣은 날짜 → item_id (요리 완료도 같은 순서)
LOT_USE_ORDER = ("is_frozen", "purchase_date", "item_id")


# 먼저 쓸 1건 다 씀 (칩 메뉴 1건 다 씀, REC-05 요리 완료도 이 함수를 씀)
@transaction.atomic
def use_oldest_item(
    user, group, event_type=InventoryEvent.EventType.USED_UP, today=None, completion=None
):
    """
    재료 그룹의 보관 중인 건 중 LOT_USE_ORDER 순으로 첫 건을 다 씀 처리합니다.
    얼리지 않은 건이 있으면 그중 가장 오래된 건, 모두 얼렸으면 얼린 건 중 가장 오래된 건입니다.

    - user: 재고 주인 (User)
    - group: 재료 그룹 (IngredientGroup)
    - event_type: used_up (칩 메뉴) / consumed (요리 완료)
    - today: 처리 날짜 (None이면 오늘, 테스트용)
    - completion: 요리 완료 (consumed일 때 이벤트에 연결)
    - 반환: (재고, 이벤트, 남은 active 건수)
    """

    today = today or timezone.localdate()

    # 첫 건만 잠금 (동시에 같은 건을 고르면 뒤 요청은 잠금이 풀린 뒤 상태가 바뀐 걸 보고 빠짐)
    item = (
        InventoryItem.objects.select_for_update(of=("self",))
        .filter(user=user, status=InventoryItem.Status.ACTIVE, ingredient__group=group)
        .order_by(*LOT_USE_ORDER)
        .first()
    )
    if item is None:
        raise ConflictError("이미 처리된 재료예요.")

    item.status = InventoryItem.Status.USED_UP
    item.save(update_fields=["status", "updated_at"])
    event = InventoryEvent.objects.create(
        item=item, event_type=event_type, effective_date=today, completion=completion
    )

    remaining = InventoryItem.objects.filter(
        user=user, status=InventoryItem.Status.ACTIVE, ingredient__group=group
    ).count()
    return item, event, remaining


# 얼림 표시·해제 (그 그룹의 내 active 건 전부, 칩 메뉴 "얼려 뒀어요"·"녹였어요")
@transaction.atomic
def set_group_frozen(user, group, is_frozen):
    """
    재료 그룹의 보관 중인 건을 모두 얼린 재료(또는 녹인 재료)로 바꿉니다.
    재고가 늘거나 줄지 않으므로 이벤트와 점수는 남기지 않고, 반대로 다시 눌러 되돌립니다.

    - user: 재고 주인 (User)
    - group: 재료 그룹 (IngredientGroup)
    - is_frozen: 얼렸으면 True, 녹였으면 False
    - 반환: 보관 중인 건수 (이미 같은 상태인 건도 포함)
    """

    # item_id 순으로 잠금 (칩 끄기와 같은 순서, 동시에 끄면 뒤 요청은 빈 목록을 받음)
    items = list(
        InventoryItem.objects.select_for_update(of=("self",))
        .filter(user=user, status=InventoryItem.Status.ACTIVE, ingredient__group=group)
        .order_by("item_id")
    )
    if not items:
        raise ConflictError("이미 처리된 재료예요.")

    for item in items:
        item.is_frozen = is_frozen
        item.save(update_fields=["is_frozen", "updated_at"])
    return len(items)


# 칩 처리 되돌리기로 되돌릴 수 있는 이벤트와 되돌린 뒤 재고 상태 (P0: 점수 없는 이벤트만)
REVERT_TARGET_STATUS = {
    InventoryEvent.EventType.TURNED_OFF: InventoryItem.Status.ACTIVE,
    InventoryEvent.EventType.USED_UP: InventoryItem.Status.ACTIVE,
    InventoryEvent.EventType.CREATED: InventoryItem.Status.CANCELLED,  # 빈 칩·직접 추가 취소
}

# 원래 이벤트가 만든 재고 상태 (되돌리기 직전에 재고가 이 상태여야 함)
EVENT_RESULT_STATUS = {
    InventoryEvent.EventType.TURNED_OFF: InventoryItem.Status.USED_UP,
    InventoryEvent.EventType.USED_UP: InventoryItem.Status.USED_UP,
    InventoryEvent.EventType.CREATED: InventoryItem.Status.ACTIVE,
}


# 칩 처리 되돌리기 (여러 이벤트를 한 트랜잭션으로, 하나라도 안 되면 전부 실패)
@transaction.atomic
def revert_events(user, event_ids, now=None):
    """
    칩 끄기·1건 다 씀·빈 칩 추가를 되돌립니다. 같은 재고 행이 원래 넣은 날짜 그대로 돌아옵니다.

    - user: 재고 주인 (User)
    - event_ids: 되돌릴 이벤트 ID 목록 (중복 없음, serializer가 확인)
    - now: 기준 시각 (None이면 지금, 테스트용)
    - 반환: [(원래 이벤트, reverted 이벤트, 재고), ...] event_ids 순
    """

    now = now or timezone.now()

    # 이벤트 조회: 하나라도 없거나 남의 것이면 404 (남의 이벤트가 있는지 알려 주지 않음)
    events = {
        event.event_id: event
        for event in InventoryEvent.objects.filter(event_id__in=event_ids, item__user=user)
    }
    if len(events) != len(event_ids):
        raise NotFound("되돌릴 처리를 찾을 수 없어요.")

    # 재고 행을 item_id 순으로 잠근 뒤 검사 (동시에 되돌리기·다른 처리가 들어와도 순서대로)
    item_ids = sorted({event.item_id for event in events.values()})
    items = {
        item.item_id: item
        for item in InventoryItem.objects.select_for_update(of=("self",))
        .filter(item_id__in=item_ids)
        .order_by("item_id")
    }

    # 재고마다 마지막 이벤트 (잠근 뒤에 읽어야 그 사이 다른 처리를 놓치지 않음)
    latest_event_ids = dict(
        InventoryEvent.objects.filter(item_id__in=item_ids)
        .values("item_id")
        .annotate(latest=Max("event_id"))
        .values_list("item_id", "latest")
    )

    # 검사: 하나라도 어기면 전부 실패
    for event in events.values():
        item = items[event.item_id]
        if event.event_type not in REVERT_TARGET_STATUS:
            raise RevertNotAllowed("점수가 걸린 처리는 되돌릴 수 없어요.")
        if now - event.created_at > timedelta(hours=REVERT_HOURS):
            raise RevertNotAllowed("처리한 지 24시간이 지나 되돌릴 수 없어요.")
        # 이미 되돌렸거나(reverted가 마지막) 이후 다른 처리가 있으면 마지막 이벤트가 아님
        if latest_event_ids[event.item_id] != event.event_id:
            raise RevertNotAllowed("이미 되돌렸거나 이후에 다른 처리가 있어요.")
        if item.status != EVENT_RESULT_STATUS[event.event_type]:
            raise RevertNotAllowed("이미 되돌렸거나 이후에 다른 처리가 있어요.")

    # 처리: 상태 되돌리기 + reverted 이벤트 (점수·집계는 원래 날짜로)
    results = []
    for event_id in event_ids:
        event = events[event_id]
        item = items[event.item_id]
        item.status = REVERT_TARGET_STATUS[event.event_type]
        item.save(update_fields=["status", "updated_at"])
        reverted = InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.REVERTED,
            reverted_event=event,
            effective_date=event.effective_date,
        )
        results.append((event, reverted, item))

    return results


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
    그룹별 기준일로 먼저 쓸 재료 그룹을 고릅니다. (양념은 호출 전에 제외)

    - group_dates: {group_id: 기준일} (dict[int, date]), 빠를수록 먼저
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


# 얼린 재료의 보관 기준 일수 (재료와 상관없이 같은 값, 바꾸려면 여기만 고침)
FROZEN_KEEP_DAYS = 90


# 먼저 쓸 재료 그룹 (추천·요리 완료 점수에서 같은 결과를 써야 함)
def get_use_first_group_ids(user, today=None):
    """
    먼저 쓸 재료 그룹 ID를 반환합니다. (양념 제외, 없으면 빈 set)

    - user: 재고 주인 (User)
    - today: 기준 날짜 (지금 규칙은 날짜 순서만 보므로 쓰지 않음, 함수 형식 유지용)
    - 반환: 재료 그룹 ID 집합 (set[int])

    넣은 날짜만 보면 오래가는 김치가 늦게 산 우유보다 항상 먼저 뽑혀서,
    기준일(넣은 날짜 + 그룹의 보관 기준 일수)이 빠른 순으로 고름
    얼린 건은 90일로 계산하고(원래 더 긴 재료는 그대로), 여러 건이면 가장 빠른 기준일을 씀
    기준일은 순서를 정할 때만 쓰고 화면이나 API에 내보내지 않음 (소비기한이 아님)
    """

    # 그룹마다 얼린 건·얼리지 않은 건으로 나눠 가장 오래된 넣은 날짜 (그룹당 최대 2줄)
    rows = (
        InventoryItem.objects.filter(user=user, status=InventoryItem.Status.ACTIVE)
        .exclude(ingredient__group__category=SEASONING_CATEGORY)
        .values("ingredient__group_id", "ingredient__group__keep_days", "is_frozen")
        .annotate(oldest=Min("purchase_date"))
        .order_by()
    )

    # 그룹의 기준일 = 두 줄 중 빠른 쪽 (얼린 돼지고기가 있어도 새로 산 냉장 돼지고기가 먼저)
    base_dates = {}
    for row in rows:
        group_id = row["ingredient__group_id"]
        keep_days = row["ingredient__group__keep_days"]
        if row["is_frozen"]:
            keep_days = max(keep_days, FROZEN_KEEP_DAYS)
        base_date = row["oldest"] + timedelta(days=keep_days)
        base_dates[group_id] = min(base_date, base_dates.get(group_id, base_date))

    return select_use_first(base_dates, get_use_first_ratio())

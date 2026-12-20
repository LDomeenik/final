"""
재고 관련 계산·저장 로직을 모아 둔 파일입니다.
뷰와 시리얼라이저는 이 함수들을 불러서 사용합니다.
"""

from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Count, F, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from common.exceptions import ConflictError
from ingredients.models import Ingredient
from scores.services import apply_judgement, judge_discard, judge_use_up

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


# 예상 소비기한 계산
def calculate_expiry_date(ingredient, storage, purchase_date):
    """
    구매일과 보관 위치별 기준 일수로 예상 소비기한을 계산합니다.

    - ingredient: 표준 재료 (Ingredient)
    - storage: 보관 위치 (fridge / freezer / room)
    - purchase_date: 구매일 (date)
    - 반환: 예상 소비기한 (date)
    """

    # 보관 위치별 기준 일수
    days = get_storage_days(ingredient, storage)

    # 일수가 None이면 처리
    if days is None:
        raise ValueError(f"{ingredient}: {storage} 보관 기준 일수가 없습니다.")

    # 구매일 + 일수 반환
    return purchase_date + timedelta(days=days)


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


# 남은 일수 계산
def calculate_days_left(expiry_date, today=None):
    """
    오늘(한국 시간) 기준 예상 소비기한까지 남은 일수를 돌려줍니다.

    - expiry_date: 예상 소비기한 (date)
    - today: 기준 날짜 (생략하면 오늘, 테스트에서 고정할 때 사용)
    - 반환: 남은 일수 (int, 지나면 음수)
    """

    today = today or timezone.localdate()

    return (expiry_date - today).days


# 재고 등록 (재료 직접 추가, 이후 캡처 확정에서도 재사용)
@transaction.atomic
def create_inventory_items(user, items):
    """
    검증이 끝난 재료 목록을 재고로 저장하고, 건마다 created 이벤트를 기록합니다.
    한 건이라도 실패하면 전체를 저장하지 않습니다 (하나의 트랜잭션).

    - user: 재고 주인 (User)
    - items: serializer가 정리한 목록
      [{ingredient, quantity, unit, purchase_date, storage, price, (capture_item)}]
    - 반환: 만든 재고 목록 (list[InventoryItem])
    """

    # 오늘 날짜는 한 번만 구해 모든 건에 같이 씀 (자정에 걸쳐도 날짜가 섞이지 않게)
    today = timezone.localdate()
    created_items = []

    for data in items:
        ingredient = data["ingredient"]
        storage = data["storage"]

        # 예상 소비기한 = 구매일 + 보관 위치별 일수
        expiry_date = calculate_expiry_date(ingredient, storage, data["purchase_date"])

        # 재고 생성 (처음 등록할 때는 최초 수량 = 남은 수량)
        item = InventoryItem.objects.create(
            user=user,
            ingredient=ingredient,
            capture_item=data.get("capture_item"),  # 직접 추가는 None
            purchase_date=data["purchase_date"],
            initial_quantity=data["quantity"],
            remaining_quantity=data["quantity"],
            unit=data["unit"],
            purchase_price=data["price"],
            storage=storage,
            expected_expiry_date=expiry_date,
        )

        # created 이벤트: 등록 시점 남은 일수는 임박 가점 조건 판단에 사용 (SCR-01)
        InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.CREATED,
            quantity_delta=data["quantity"],
            storage_after=storage,
            expiry_after=expiry_date,
            days_left=calculate_days_left(expiry_date, today),
            effective_date=today,
        )

        created_items.append(item)

    return created_items


# 임박 기준 (남은 일수 이하면 임박, 점수 규칙의 조건 값과 같게 관리)
EXPIRING_DAYS = 3

# 냉장 보관 재료의 칸 배치 (재료 그룹 분류 → 칸)
FRIDGE_ZONE_BY_CATEGORY = {
    "채소·과일": "vegetable",
    "음료·소스·양념": "door",
}


# 냉장고 그림의 칸
def get_zone(item):
    """
    보관 위치와 재료 그룹 분류로 냉장고 그림의 칸을 정합니다. (DB에 저장하지 않음)

    - item: 재고 (InventoryItem, ingredient__group을 함께 불러온 것)
    - 반환: freezer / fridge_shelf / vegetable / door / room_shelf
    """
    if item.storage == Ingredient.Storage.FREEZER:
        return "freezer"
    if item.storage == Ingredient.Storage.ROOM:
        return "room_shelf"
    return FRIDGE_ZONE_BY_CATEGORY.get(item.ingredient.group.category, "fridge_shelf")


# 소비기한 상태
def get_expiry_status(item, days_left):
    """
    남은 일수로 소비기한 상태를 정합니다.

    - 반환: ok(4일 이상) / expiring(0~3일) / expired(지남)
      / check_needed(지남 + 확인 요청에 응답 전)
    """
    if days_left > EXPIRING_DAYS:
        return "ok"
    if days_left >= 0:
        return "expiring"

    # 기한이 지났고, 확인 요청을 보냈는데 그 뒤로 응답이 없으면 확인 필요
    requested = item.check_requested_at
    answered = item.last_checked_at
    if requested and (answered is None or answered < requested):
        return "check_needed"
    return "expired"


# 남은 양 단계 (amount 재료)
def get_quantity_level(remaining, initial):
    """
    남은 비율로 화면 단계(많음/반쯤/조금)를 정합니다.

    - 반환: many(0.6 이상) / half(0.3 이상) / little(0.3 미만)
    """
    ratio = remaining / initial if initial else 0
    if ratio >= Decimal("0.6"):
        return "many"
    if ratio >= Decimal("0.3"):
        return "half"
    return "little"


# 냉장고 조회 대상 (로그인한 사용자의 보관 중인 재고, 응답에 쓸 재료·그룹 함께 조회)
def get_active_items(user, storage=None):
    """
    로그인한 사용자의 보관 중인 재고와 응답에 쓸 재료·그룹을 함께 조회합니다.

    - user: 재고 주인 (User)
    - storage: 보관 위치 필터 (fridge / freezer / room, None이면 전체)
    - 반환: 소비기한 빠른 순 재고 쿼리셋 (QuerySet[InventoryItem])
    """

    items = InventoryItem.objects.filter(
        user=user,
        status=InventoryItem.Status.ACTIVE,
    ).select_related("ingredient__group")

    if storage:
        items = items.filter(storage=storage)

    return items.order_by("expected_expiry_date", "item_id")


# 냉장고 상단 요약 (임박 재료 수, 확인 필요 수)
def get_inventory_summary(user, today=None):
    """
    보관 중인 재고의 요약 숫자를 DB에서 한 번에 셉니다.
    기준은 get_expiry_status()와 같습니다.

    - 반환: { "total_count", "expiring_count", "check_needed_count" }
    """

    today = today or timezone.localdate()

    # 임박: 남은 일수 0 ~ 3일 (expiry.status = expiring)
    expiring = Q(expected_expiry_date__gte=today) & Q(
        expected_expiry_date__lte=today + timedelta(days=EXPIRING_DAYS)
    )

    # 확인 필요: 기한 지남 + 확인 요청을 보냈고 그 뒤로 응답 없음
    # (expiry.state = check_needed)
    check_needed = (
        Q(expected_expiry_date__lt=today)
        & Q(check_requested_at__isnull=False)
        & (Q(last_checked_at__isnull=True) | Q(last_checked_at__lt=F("check_requested_at")))
    )

    return InventoryItem.objects.filter(
        user=user,
        status=InventoryItem.Status.ACTIVE,
    ).aggregate(
        total_count=Count("item_id"),
        expiring_count=Count("item_id", filter=expiring),
        check_needed_count=Count("item_id", filter=check_needed),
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


# 남은 가치 (원)
def calculate_remaining_value(item):
    """
    구매 가격 중 아직 남아 있는 몫을 계산합니다. (데이터 명세: 가격 x 남은 수량 / 처음 수량)

    - item: 재고 (InventoryItem)
    - 반환: 원 단위 정수 (반올림), 가격 미입력이면 None
      presence 재료는 수량이 없으므로 구매 가격 전액
    """

    # 가격이 없을 경우
    if item.purchase_price is None:
        return None

    # presence 재료면 (수량이 None)
    if item.initial_quantity is None:
        return item.purchase_price

    # 그 외는 비율로 계산 후 원 단위 반올림
    value = (item.purchase_price * item.remaining_quantity) / item.initial_quantity
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# 등록 취소 가능 여부 (INV-07: 등록 이후 다른 처리가 없는 재고만)
def is_cancelable(item):
    """
    등록(created) 이후 다른 처리가 없는 보관 중 재고인지 확인합니다.
    이벤트가 created 하나 뿐이면 등록 후 아무 처리도 하지 않은 상태입니다.

    - item: 재고 (get_user_item()으로 이벤트를 미리 불러온 것)
    - 반환: bool
    """

    return item.status == InventoryItem.Status.ACTIVE and len(item.events.all()) == 1


# 보관 위치를 바꿀 때 새 예상 소비기한
def calculate_moved_expiry_date(item, new_storage, today):
    """
    보관 위치를 바꿀 때의 새 예상 소비기한을 계산합니다. (기능 명세 INV-05)

    - item: 재고 (지금 보관 위치·소비기한·재료를 가진 것)
    - new_storage: 옮길 보관 위치
    - today: 기준 날짜 (변경일)
    - 반환: (새 예상 소비기한, 해동 여부)
    """
    ingredient = item.ingredient
    current = item.expected_expiry_date
    thawed = (
        item.storage == Ingredient.Storage.FREEZER and new_storage != Ingredient.Storage.FREEZER
    )

    # 직접 수정한 기한은 그대로 (해동 여부는 그대로 알려줌)
    if item.expiry_source == InventoryItem.ExpirySource.MANUAL:
        return current, thawed

    # 냉동으로: 오늘 + 냉동 일수 (늘어날 수 있음)
    if new_storage == Ingredient.Storage.FREEZER:
        days = get_storage_days(ingredient, Ingredient.Storage.FREEZER)
        return today + timedelta(days=days), thawed

    # 해동: MIN(현재, 오늘 + 해동 후 일수(없으면 1일))
    if thawed:
        days = 1 if ingredient.thawed_days is None else ingredient.thawed_days
        return min(current, today + timedelta(days=days)), thawed

    # 그 외: MIN(현재, 오늘 + 새 위치 일수)
    days = get_storage_days(ingredient, new_storage)
    return min(current, today + timedelta(days=days)), thawed


# 보관 위치 통째로 이동 (P0, 소분은 INV-09)
@transaction.atomic
def move_inventory_item(item_id, storage):
    """
    재고를 잠근 뒤 보관 위치와 예상 소비기한을 바꾸고 storage_changed 이벤트를 기록합니다.

    - item_id: 재고 ID (소유자 확인은 뷰에서 get_user_item()으로 먼저 함)
    - storage: 옮길 보관 위치 (serializer 검증을 마친 값)
    - 반환: 해동 여부 (bool)
    - 예외: active가 아니면 ConflictError (409)
    """
    # 행 잠금: 이 트랜잭션이 끝날 때까지 다른 요청이 같은 재고를 바꾸지 못함
    item = InventoryItem.objects.select_for_update().select_related("ingredient").get(pk=item_id)

    if item.status != InventoryItem.Status.ACTIVE:
        raise ConflictError("보관 중인 재료만 옮길 수 있어요.")

    today = timezone.localdate()
    before_storage, before_expiry = item.storage, item.expected_expiry_date
    new_expiry, thawed = calculate_moved_expiry_date(item, storage, today)

    # 재고 변경
    item.storage = storage
    item.expected_expiry_date = new_expiry
    item.save(update_fields=["storage", "expected_expiry_date", "updated_at"])

    # 이력
    InventoryEvent.objects.create(
        item=item,
        event_type=InventoryEvent.EventType.STORAGE_CHANGED,
        storage_before=before_storage,
        storage_after=storage,
        expiry_before=before_expiry,
        expiry_after=new_expiry,
        days_left=calculate_days_left(new_expiry, today),
        effective_date=today,
    )

    return thawed


# 남은 양이 바뀔 때의 금액 변화 (원)
def calculate_value_delta(item, before, after):
    """
    남은 양이 before → after로 바뀔 때의 금액 변화를 계산합니다.
    줄어들면 소진 금액(양수), 늘어나면 앞선 기록을 바로잡는 음수입니다.

    - item: 재고 (구매 가격·처음 수량을 가진 것)
    - before, after: 바뀌기 전·후 남은 수량 (Decimal)
    - 반환: 원 단위 정수 (반올림), 가격 미입력이면 None
    """
    if item.purchase_price is None:
        return None

    value = (item.purchase_price * (before - after)) / item.initial_quantity
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# 남은 양 단계 → 처음 양 대비 비율 (API 명세: 80% / 50% / 20%)
LEVEL_RATIOS = {"many": Decimal("0.8"), "half": Decimal("0.5"), "little": Decimal("0.2")}

# 사용량 단계 -> 남은 양 대비 비율 (API 명세 REC-05: 100% / 50% / 25%)
USAGE_RATIOS = {"all": Decimal("1"), "half": Decimal("0.5"), "little": Decimal("0.25")}
MIN_AMOUNT = Decimal("0.01")  # amount 재료 최소 차감량 (반올림해서 0이 되는 것 방지)


# 사용량 -> 차감 수량 (REC-05)
def calculate_usage_quantity(item, usage_level, count=None):
    """
    요리 완료에서 고른 사용량을 실제로 줄일 수량으로 바꿉니다.
    amount 재료는 남은 양 기준 비율, count 재료는 입력한 개수 그대로입니다.

    - item: 재고 (quantity_mode, remaining_quantity만 사용)
    - usage_level: all / half / little (amount), count (count)
    - count: count 재료의 사용 개수 (1 이상 남은 개수 이하)
    - 반환: 차감 수량 (Decimal, 0 초과 남은 수량 이하)
    - 예외: presence 재료·방식 불일치·개수 범위 오류 ValidationError (400)
    """
    mode = item.ingredient.quantity_mode
    remaining = item.remaining_quantity

    # presence 재료: 차감 대상 아님
    if mode == Ingredient.QuantityMode.PRESENCE:
        raise ValidationError("있음/없음으로 관리하는 재료는 차감할 수 없어요.")

    # count 재료: usage_level은 count만, 개수는 1 이상 남은 개수 이하
    if mode == Ingredient.QuantityMode.COUNT:
        if usage_level != "count":
            raise ValidationError("사용량 형식이 재료와 맞지 않아요.")
        elif count is None or count < 1:
            raise ValidationError("사용 개수는 1개 이상이어야 해요.")
        elif count > remaining:
            raise ValidationError("남은 개수보다 많이 쓸 수 없어요.")

        return Decimal(count)

    # amount 재료: all / half / little만, 남은 양 x 비율 -> 소수 둘째 자리 반올림, 0이면 MIN_AMOUNT
    if usage_level not in USAGE_RATIOS:
        raise ValidationError("사용량 형식이 재료와 맞지 않아요.")

    quantity = (remaining * USAGE_RATIOS[usage_level]).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return max(quantity, MIN_AMOUNT)


# 재고 수정 (개봉·남은 양·소비기한, 한 번에 한 종류)
@transaction.atomic
def update_inventory_item(item_id, field, value):
    """
    재고를 잠근 뒤 요청 종류에 따라 수정하고, 필요한 이벤트를 기록합니다.
    바뀔 것이 없으면(이미 개봉, 이미 그 단계) 아무것도 바꾸지 않습니다.

    - item_id: 재고 ID (소유자 확인은 뷰에서 get_user_item()으로 먼저 함)
    - field, value: serializer가 정리한 수정 종류와 값
    - 예외: active가 아니면 ConflictError (409)
    """
    item = InventoryItem.objects.select_for_update().select_related("ingredient").get(pk=item_id)

    if item.status != InventoryItem.Status.ACTIVE:
        raise ConflictError("보관 중인 재료만 수정할 수 있어요.")

    today = timezone.localdate()

    # 개봉: 소비기한 = MIN(현재, 오늘 + 개봉 후 일수), manual이어도 적용
    if field == "is_opened":
        if item.is_opened:
            return  # 이미 개봉 → 변경 없음

        before_expiry = item.expected_expiry_date
        new_expiry = min(before_expiry, today + timedelta(days=item.ingredient.opened_days))

        item.is_opened = True
        item.opened_at = today
        item.expected_expiry_date = new_expiry
        item.save(update_fields=["is_opened", "opened_at", "expected_expiry_date", "updated_at"])

        InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.OPENED,
            expiry_before=before_expiry,
            expiry_after=new_expiry,
            days_left=calculate_days_left(new_expiry, today),
            effective_date=today,
        )
        return

    # 소비기한 직접 수정: 이후 자동 재계산 제외, 이벤트 없음
    if field == "expected_expiry_date":
        item.expected_expiry_date = value
        item.expiry_source = InventoryItem.ExpirySource.MANUAL
        item.save(update_fields=["expected_expiry_date", "expiry_source", "updated_at"])
        return

    # 남은 양 수정 (count: 개수 그대로 / amount: 단계 → 비율)
    before = item.remaining_quantity
    if field == "remaining_level":
        # 이미 그 단계 안이면 바꾸지 않음
        if get_quantity_level(before, item.initial_quantity) == value:
            return
        after = (item.initial_quantity * LEVEL_RATIOS[value]).quantize(Decimal("0.01"))
    else:
        after = value

    if after == before:
        return

    item.remaining_quantity = after
    item.save(update_fields=["remaining_quantity", "updated_at"])

    InventoryEvent.objects.create(
        item=item,
        event_type=InventoryEvent.EventType.ADJUSTED,
        quantity_delta=after - before,
        value_delta=calculate_value_delta(item, before, after),
        days_left=calculate_days_left(item.expected_expiry_date, today),
        effective_date=today,
    )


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


# 레시피 차감 (REC-05 요리 완료에서 호출하는 공통 함수)
@transaction.atomic
def consume_inventory_items(user, usages, today=None):
    """
    차감할 재고를 item_id 순으로 잠근 뒤 사용량만큼 줄이고, 재료마다 consumed 이벤트를 기록합니다.
    남은 수량이 0이 되면 used_up으로 바꿉니다. 점수는 기록하지 않습니다 (REC-05가 반환값으로 판정).

    잠금 순서: 재고 행(item_id 순) → 주간 점수 행
    REC-05는 이 함수와 apply_judgement()를 하나의 transaction.atomic 안에서 부릅니다.

    - user: 재고 주인 (User)
    - usages: [{"item_id": 1203, "usage_level": "count", "count": 1},
               {"item_id": 1188, "usage_level": "half"}]
      usage_level: amount 재료 all / half / little (남은 양의 100% / 50% / 25%),
                   count 재료 count + count(1 이상 남은 개수 이하)
      none·presence 재료는 넘기지 않음 (REC-05 serializer에서 제외)
    - today: 기준 날짜 (기본 오늘, 테스트용)
    - 반환: [(재고, consumed 이벤트), ...] item_id 순
    - 예외: 같은 재고 중복·사용량 오류·presence 재료 400,
            내 재고가 아님 404, active가 아님 409
    """
    today = today or timezone.localdate()

    # 입력 검사: 비어 있으면 빈 목록, 같은 item_id 중복이면 400
    if not usages:
        return []

    item_ids = [usage["item_id"] for usage in usages]
    if len(set(item_ids)) != len(item_ids):
        raise ValidationError("같은 재료를 두 번 넣을 수 없어요.")

    # 잠금: 내 재고만, item_id 순 (list()로 평가하는 순간 잠김)
    # of=("self",): 재고 행만 잠금 (함께 불러온 재료 행까지 잠그면 다른 사용자 요청과 엉킬 수 있음)
    items = list(
        InventoryItem.objects.select_for_update(of=("self",))
        .select_related("ingredient")
        .filter(user=user, pk__in=item_ids)
        .order_by("pk")
    )

    # 개수가 모자라면 남의 재고이거나 없는 재고 -> 404
    if len(items) != len(item_ids):
        raise NotFound("재고를 찾을 수 없어요.")

    # item_id -> 사용량
    usage_by_id = {usage["item_id"]: usage for usage in usages}

    results = []
    for item in items:
        # 잠근 뒤 상태 다시 확인 (다른 탭에서 이미 처리했을 수 있음)
        if item.status != InventoryItem.Status.ACTIVE:
            raise ConflictError("재고가 바뀌었어요. 다시 확인해 주세요.")

        # 차감 수량 계산, 이벤트의 남은 일수는 차감 시점 기준
        usage = usage_by_id[item.pk]
        quantity = calculate_usage_quantity(item, usage["usage_level"], usage.get("count"))
        before = item.remaining_quantity
        after = before - quantity

        # 재고 변경: 남은 수량 줄이기, 0이면 used_up
        item.remaining_quantity = after
        update_fields = ["remaining_quantity", "updated_at"]
        if after == 0:
            item.status = InventoryItem.Status.USED_UP
            update_fields.append("status")
        item.save(update_fields=update_fields)

        # 이력 (이벤트 합계 = 현재 수량이 되도록 사용량을 음수로 기록)
        event = InventoryEvent.objects.create(
            item=item,
            event_type=InventoryEvent.EventType.CONSUMED,
            usage_level=usage["usage_level"],
            quantity_delta=-quantity,
            value_delta=calculate_value_delta(item, before, after),
            days_left=calculate_days_left(item.expected_expiry_date, today),
            effective_date=today,
        )

        results.append((item, event))

    return results


# 다 씀·버림 처리 (INV-06)
FINISH_STATUS = {
    InventoryEvent.EventType.USED_UP: InventoryItem.Status.USED_UP,
    InventoryEvent.EventType.DISCARDED: InventoryItem.Status.DISCARDED,
}


@transaction.atomic
def finish_inventory_item(item_id, event_type):
    """
    재고를 잠근 뒤 다 씀·버림으로 끝내고, 이벤트와 점수를 한 트랜잭션에서 기록합니다.
    점수 기록이 실패하면 재고 변경과 이벤트도 함께 취소됩니다.

    잠금 순서: 재고 행 → 주간 점수 행 (요리 완료 REC-05도 같은 순서로 잠가 교착을 피함)

    - item_id: 재고 ID (소유자 확인은 뷰에서 get_user_item()으로 먼저 함)
    - event_type: InventoryEvent.EventType.USED_UP 또는 DISCARDED
    - 반환: (재고 이벤트, score 딕셔너리)
    - 예외: active가 아니면 ConflictError (409)
    """
    item = (
        InventoryItem.objects.select_for_update()
        .select_related("ingredient", "user")
        .get(pk=item_id)
    )

    if item.status != InventoryItem.Status.ACTIVE:
        raise ConflictError("이미 처리된 재료예요.")

    today = timezone.localdate()
    days_left = calculate_days_left(item.expected_expiry_date, today)

    # 금액은 수량을 0으로 바꾸기 전에 계산 (presence 재료는 구매 가격 전액)
    value = calculate_remaining_value(item)
    before = item.remaining_quantity

    # 재고 변경: 상태 + 남은 수량 0 (presence 재료는 수량이 없으므로 그대로 NULL)
    item.status = FINISH_STATUS[event_type]
    if before is not None:
        item.remaining_quantity = Decimal("0")
    item.save(update_fields=["status", "remaining_quantity", "updated_at"])

    # 이력 (이벤트 합계 = 현재 수량이 되도록 남은 양 전부를 음수로 기록)
    event = InventoryEvent.objects.create(
        item=item,
        event_type=event_type,
        quantity_delta=-before if before is not None else None,
        value_delta=value,
        days_left=days_left,
        effective_date=today,
    )

    # 점수 판정 → 기록 (같은 트랜잭션)
    if event_type == InventoryEvent.EventType.USED_UP:
        created_days_left = (
            item.events.filter(event_type=InventoryEvent.EventType.CREATED)
            .values_list("days_left", flat=True)
            .first()
        )
        judgement = judge_use_up(item, days_left, created_days_left, today)
    else:
        judgement = judge_discard(item, value)

    score = apply_judgement(item.user, judgement, item=item, inventory_event=event, today=today)

    return event, score


# ---------- v2 공통 함수: 보유·먼저 쓸 재료 (REC-01·03·04에서 사용) ----------

# 양념 분류 이름 (ingredients 컬럼 정리 PR에서 '소스·양념'으로 바뀜)
SEASONING_CATEGORY = "음료·소스·양념"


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

    raise NotImplementedError("INV-04 v2에서 구현 (동점 규칙 테스트 먼저)")


# 먼저 쓸 재료 그룹 (추천·요리 완료 점수에서 같은 결과를 써야 함)
def get_use_first_group_ids(user, today=None):
    """
    먼저 쓸 재료 그룹 ID를 반환합니다. (양념 제외, 없으면 빈 set)

    - user: 재고 주인 (User)
    - today: 기준 날짜 (None이면 오늘, 테스트용)
    - 반환: 재료 그룹 ID 집합 (set[int])
    """

    # TODO(INV-04 v2): 그룹별 MIN(purchase_date) 집계 → select_use_first 호출
    return set()

"""
재고 관련 계산·저장 로직을 모아 둔 파일입니다.
뷰와 시리얼라이저는 이 함수들을 불러서 사용합니다.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, F, Q
from django.utils import timezone

from ingredients.models import Ingredient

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

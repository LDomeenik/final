"""
재고 관련 계산·저장 로직을 모아 둔 파일입니다.
뷰와 시리얼라이저는 이 함수들을 불러서 사용합니다.
"""

from datetime import timedelta

from django.utils import timezone

from ingredients.models import Ingredient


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

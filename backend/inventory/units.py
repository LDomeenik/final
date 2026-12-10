"""
재료 수량의 단위를 재료의 기본 단위(개 / g / ml)로 바꾸는 파일입니다.
재료 직접 추가(INV-03)와 캡처 저장(INV-02)에서 함께 사용합니다.
"""

import unicodedata

# 받는 단위 → (종류, 기본 단위로 바꿀 때 곱할 값)
UNIT_TABLE = {
    # 무게 (기본 단위 g)
    "g": ("weight", 1),
    "kg": ("weight", 1000),
    # 부피 (기본 단위 ml)
    "ml": ("volume", 1),
    "l": ("volume", 1000),
    # 개수 (기본 단위 개)
    "개": ("count", 1),
    "개입": ("count", 1),
    "구": ("count", 1),
}

# 재료의 기본 단위 → 종류
DEFAULT_UNIT_KIND = {
    "g": "weight",
    "ml": "volume",
    "개": "count",
}


# 단위 정규화
def normalize_unit(unit):
    """
    표기가 다른 단위를 비교할 수 있는 모양으로 맞춥니다.

    - unit: 입력 단위 (예: " KG", "㎖", "ℓ")
    - 반환: 정규화한 단위 (예: "kg", "ml", "l")
    """

    # 앞뒤 공백 제거
    unit = unit.strip()

    # NFKC 정규화 (㎖ → ml, ℓ → l)
    unit = unicodedata.normalize("NFKC", unit)

    # 소문자로 변환
    unit = unit.lower()

    return unit


# 기본 단위로 변환
def convert_to_default_unit(ingredient, quantity, unit):
    """
    입력 수량을 재료의 기본 단위로 바꿔서 돌려줍니다.

    - ingredient: 표준 재료 (Ingredient, default_unit이 개 / g / ml인 재료)
    - quantity: 입력 수량 (Decimal 또는 int)
    - unit: 입력 단위 (None이나 빈 값이면 기본 단위로 봄)
    - 반환: 기본 단위로 바꾼 수량
    - 예외: 모르는 단위이거나, 재료의 기본 단위와 종류가 다르면 ValueError
    """

    # 단위를 안 보냈으면 그대로 반환 (정규화 전에 None을 거름)
    if unit is None:
        return quantity

    # 단위 정규화
    unit = normalize_unit(unit)

    # 정규화된 단위가 공백이라면 그대로 반환
    if not unit:
        return quantity

    # 모르는 단위면 중단
    if unit not in UNIT_TABLE:
        raise ValueError(f"{unit}은 쓸 수 없는 단위예요. g, kg, ml, l, 개 중에서 골라주세요.")

    # 입력 단위와 재료 기본 단위의 종류가 다르면 중단 (예: g → ml)
    kind, factor = UNIT_TABLE[unit]
    default_kind = DEFAULT_UNIT_KIND.get(ingredient.default_unit)

    if default_kind is None:
        raise ValueError(f"{ingredient.ingredient_name}은(는) 수량을 입력하지 않는 재료예요.")

    if kind != default_kind:
        raise ValueError(
            f"{ingredient.ingredient_name}은(는) {ingredient.default_unit} 단위로 입력해 주세요."
        )

    # 수량 × 곱할 값 반환
    return quantity * factor

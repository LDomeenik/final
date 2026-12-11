"""
재고 API의 입력 검증을 모아 둔 파일입니다.
요청 값을 검사해서 서비스 함수가 바로 저장할 수 있는 모양으로 바꿉니다.
(기본 단위 수량, 재료 객체 등)
"""

from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from ingredients.models import Ingredient

from .models import InventoryItem
from .services import (
    calculate_days_left,
    get_available_storages,
    get_expiry_status,
    get_quantity_level,
)
from .services import get_zone as calculate_zone
from .units import convert_to_default_unit

# DB에 저장할 수 있는 최대 수량 (inventory_item.remaining_quantity: NUMERIC(10,2))
MAX_QUANTITY = Decimal("99999999.99")

# 한 번에 추가할 수 있는 재료 수 (API 명세 INV-03)
MAX_ITEMS = 20


# 재료 직접 추가: 1건 검증
class InventoryItemCreateSerializer(serializers.Serializer):
    """
    재료 1건의 입력을 검증하고, 저장에 필요한 값으로 바꿉니다.

    - ingredient_id: 표준 재료 ID (필수)
    - quantity: 수량 (count·amount 재료는 필수, presence 재료는 무시)
    - unit: 입력 단위 (생략하면 재료 기본 단위, 예: kg → g으로 변환)
    - purchase_date: 구매일 (생략하면 오늘, 미래 불가)
    - storage: 보관 위치 (생략하면 재료 기본 보관 위치)
    - price: 구매 가격 (원, 선택)
    """

    # 필드 정의: 형식 검사 (값의 의미는 validate()에서 검사)
    ingredient_id = serializers.PrimaryKeyRelatedField(
        queryset=Ingredient.objects.select_related("group"),
        source="ingredient",  # 검증 후 validated_data에는 "ingredient"(객체)로 들어감
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )
    quantity = serializers.DecimalField(
        max_digits=12,  # kg·l 입력을 고려해 변환 전에는 여유 있게 받고, 변환 후에 상한 검사
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    unit = serializers.CharField(
        max_length=10,
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    purchase_date = serializers.DateField(required=False)
    storage = serializers.ChoiceField(
        choices=Ingredient.Storage.choices,
        required=False,
        error_messages={"invalid_choice": "보관 위치는 냉장·냉동·실온 중에서 골라 주세요."},
    )
    price = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=0,
        error_messages={"min_value": "가격은 0원 이상이어야 해요."},
    )

    # 값의 의미 검사 (재료에 따라 규칙이 달라서 필드 단위가 아니라 한 번에 검사)
    def validate(self, attrs):
        ingredient = attrs["ingredient"]
        today = timezone.localdate()
        errors = {}

        # 구매일: 생략하면 오늘, 미래는 거부
        purchase_date = attrs.get("purchase_date") or today
        if purchase_date > today:
            errors["purchase_date"] = "구매일은 오늘 이후로 정할 수 없어요."

        # 보관 위치: 생략하면 기본값, 기준 일수가 없는 위치는 거부 (예: 계란 냉동)
        storage = attrs.get("storage") or ingredient.default_storage
        if storage not in get_available_storages(ingredient):
            label = Ingredient.Storage(storage).label
            errors["storage"] = f"{ingredient.ingredient_name}은(는) {label} 보관할 수 없어요."

        # 수량·단위: presence 재료는 수량을 받지 않음 (들어와도 무시)
        if ingredient.quantity_mode == Ingredient.QuantityMode.PRESENCE:
            quantity = None
            unit = None
        else:
            quantity, quantity_errors = self._clean_quantity(ingredient, attrs)
            errors.update(quantity_errors)
            unit = ingredient.default_unit

        # 오류를 한 번에 돌려줌 (첫 오류에서 멈추지 않고 이 건의 모든 오류를 보여줌)
        if errors:
            raise serializers.ValidationError(errors)

        # 서비스 함수가 받을 모양으로 정리
        return {
            "ingredient": ingredient,
            "quantity": quantity,
            "unit": unit,
            "purchase_date": purchase_date,
            "storage": storage,
            "price": attrs.get("price"),
        }

    # 수량 검사·변환 (count·amount 재료)
    def _clean_quantity(self, ingredient, attrs):
        """
        수량을 검사하고 재료 기본 단위로 바꿉니다.

        - 반환: (기본 단위 수량 또는 None, 오류 딕셔너리)
        """
        quantity = attrs.get("quantity")

        if quantity is None:
            return None, {"quantity": "수량을 입력해 주세요."}
        if quantity <= 0:
            return None, {"quantity": "수량은 0보다 커야 해요."}

        # 단위 변환 (모르는 단위, 종류가 다른 단위는 ValueError)
        try:
            converted = convert_to_default_unit(ingredient, quantity, attrs.get("unit"))
        except ValueError as e:
            return None, {"unit": str(e)}

        # 저장 형식(소수 둘째 자리)으로 맞추고 상한 검사
        converted = Decimal(converted).quantize(Decimal("0.01"))
        if converted > MAX_QUANTITY:
            return None, {"quantity": "수량이 너무 커요."}

        # 개수 재료는 정수만 (예: 계란 1.5개 불가)
        if ingredient.quantity_mode == Ingredient.QuantityMode.COUNT and converted % 1 != 0:
            return None, {"quantity": "개수는 정수로 입력해 주세요."}

        return converted, {}


# 재료 직접 추가: 여러 건 (1~20건)
class InventoryItemBulkCreateSerializer(serializers.Serializer):
    """
    재료 여러 건을 한 번에 받습니다. 한 건이라도 오류면 전체를 저장하지 않습니다.

    - items: 재료 목록 (InventoryItemCreateSerializer, 1~20건)
    """

    items = InventoryItemCreateSerializer(many=True)

    # 건수 검사
    def validate_items(self, value):
        if not 1 <= len(value) <= MAX_ITEMS:
            raise serializers.ValidationError(f"재료는 1~{MAX_ITEMS}개까지 한 번에 넣을 수 있어요.")
        return value


# 냉장고 조회: query string 검증
class InventoryItemListQuerySerializer(serializers.Serializer):
    """
    냉장고 조회(GET)의 query string을 검증합니다.
    잘못된 값이면 400으로 응답합니다.

    - storage: 보관 위치 필터 (fridge / freezer / room, 생략하면 전체)
    """

    storage = serializers.ChoiceField(
        choices=Ingredient.Storage.choices,
        required=False,
        error_messages={"invalid_choice": "보관 위치는 냉장·냉동·실온 중에서 골라 주세요."},
    )


# 남은 양 단계 → 화면 문구
LEVEL_TEXT = {"many": "많음", "half": "반쯤", "little": "조금"}


# 숫자를 JSON 숫자로 (Decimal은 DRF가 문자열로 바꾸기 때문에, 정수면 int·아니면 float)
def to_number(value):
    if value is None:
        return None
    return int(value) if value == value.to_integral_value() else float(value)


# 재고 응답 (냉장고 목록·재료 추가 결과 공용)
class InventoryItemSerializer(serializers.ModelSerializer):
    """
    재고 1건을 API 명세의 냉장고 목록 형식으로 내보냅니다.
    zone·quantity·expiry는 DB에 없는 표시용 값이라 서버가 계산합니다.
    """

    ingredient = serializers.SerializerMethodField()
    zone = serializers.SerializerMethodField()
    quantity = serializers.SerializerMethodField()
    expiry = serializers.SerializerMethodField()
    is_sharing = serializers.SerializerMethodField()

    class Meta:
        model = InventoryItem
        fields = [
            "item_id",
            "ingredient",
            "storage",
            "zone",
            "purchase_date",
            "purchase_price",
            "is_opened",
            "quantity",
            "expiry",
            "is_sharing",
            "created_at",
        ]

    # 재료 요약 (그림 키·수량 방식 포함)
    def get_ingredient(self, obj):
        ingredient = obj.ingredient
        return {
            "ingredient_id": ingredient.ingredient_id,
            "ingredient_name": ingredient.ingredient_name,
            "group_id": ingredient.group.group_id,
            "group_name": ingredient.group.group_name,
            "icon": ingredient.group.icon,
            "quantity_mode": ingredient.quantity_mode,
        }

    def get_zone(self, obj):
        return calculate_zone(obj)

    # 수량 표시 (개수 / 많음·반쯤·조금 / 있음)
    def get_quantity(self, obj):
        mode = obj.ingredient.quantity_mode
        remaining = to_number(obj.remaining_quantity)

        if mode == Ingredient.QuantityMode.PRESENCE:
            level, text = None, "있음"
        elif mode == Ingredient.QuantityMode.COUNT:
            level, text = None, f"{remaining}{obj.unit}"
        else:
            level = get_quantity_level(obj.remaining_quantity, obj.initial_quantity)
            text = LEVEL_TEXT[level]

        return {
            "mode": mode,
            "remaining": remaining,
            "initial": to_number(obj.initial_quantity),
            "unit": obj.unit,
            "level": level,
            "text": text,
        }

    # 소비기한 표시 (기준 날짜는 뷰가 context로 넘긴 tody, 없으면 오늘)
    def get_expiry(self, obj):
        days_left = calculate_days_left(obj.expected_expiry_date, self.context.get("today"))
        return {
            "expected_date": obj.expected_expiry_date,
            "days_left": days_left,
            "status": get_expiry_status(obj, days_left),
            "source": obj.expiry_source,
        }

    # 나눔 중 여부 (나눔은 P1 단계에서 개발, 그 전까지는 항상 False)
    def get_is_sharing(self, obj):
        return False

"""
재고 API의 입력 검증을 모아 둔 파일입니다.
요청 값을 검사해서 서비스 함수가 바로 저장할 수 있는 모양으로 바꿉니다.
(기본 단위 수량, 재료 객체 등)
"""

from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from ingredients.models import Ingredient

from .models import InventoryEvent, InventoryItem
from .services import (
    calculate_days_left,
    calculate_remaining_value,
    get_available_storages,
    get_expiry_status,
    get_quantity_level,
    is_cancelable,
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


# 보관 위치 이동: 요청 검증 (P0는 통째로만, 소분은 INV-09)
class InventoryItemMoveSerializer(serializers.Serializer):
    """
    보관 위치 이동 요청을 지금 재고 상태와 비교해 검증합니다.
    재고는 뷰가 context["item"]으로 넘깁니다.

    - storage: 옮길 보관 위치 (필수, 지금과 다른 위치, 보관 가능한 위치만)
    - quantity: 옮길 수량 (생략하거나 남은 양 전부면 통째로 이동)
    """

    storage = serializers.ChoiceField(
        choices=Ingredient.Storage.choices,
        error_messages={"invalid_choice": "보관 위치는 냉장·냉동·실온 중에서 골라 주세요."},
    )
    quantity = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
    )

    def validate(self, attrs):
        item = self.context["item"]
        ingredient = item.ingredient
        storage = attrs["storage"]
        errors = {}

        # 보관 위치: 지금과 같은 위치
        if storage == item.storage:
            errors["storage"] = f"이미 {Ingredient.Storage(storage).label} 보관 중이에요."
        # 보관 위치: 기준 일수가 없는 위치 (예: 계란 냉동)
        elif storage not in get_available_storages(ingredient):
            label = Ingredient.Storage(storage).label
            errors["storage"] = f"{ingredient.ingredient_name}은(는) {label} 보관할 수 없어요."
        # 보관 위치: 기한이 지난 재료는 냉동 불가
        elif (
            storage == Ingredient.Storage.FREEZER
            and calculate_days_left(item.expected_expiry_date) < 0
        ):
            errors["storage"] = "기한이 지난 재료는 냉동할 수 없어요."

        # 수량: presence 재료는 무시 (통째로)
        quantity = attrs.get("quantity")
        if quantity is not None and item.remaining_quantity is not None:
            if quantity <= 0:  # 0 이하
                errors["quantity"] = "수량은 0보다 커야 해요."
            elif quantity > item.remaining_quantity:  # 남은 양 초과
                errors["quantity"] = "남은 양보다 많이 옮길 수 없어요."
            # TODO(INV-09, P1): 일부만 옮기기(소분) 구현 시 이 오류를 지우고 서비스에서 split 처리
            elif quantity < item.remaining_quantity:  # 남은 양보다 적음 = 소분
                errors["quantity"] = "일부만 옮기기는 아직 지원하지 않아요."

        if errors:
            raise serializers.ValidationError(errors)

        return {"storage": storage}


# 남은 양 단계 (요청값)
QUANTITY_LEVELS = ["many", "half", "little"]


# 재고 수정: 요청 검증 (한 번에 한 종류만)
class InventoryItemUpdateSerializer(serializers.Serializer):
    """
    개봉·남은 양·소비기한 수정 요청을 지금 재고 상태와 비교해 검증합니다.
    한 번에 한 종류만 받고, 재고는 뷰가 context["item"]으로 넘깁니다.

    - is_opened: 개봉 처리 (true만 가능, 개봉 개념이 있는 재료만)
    - remaining_quantity: 남은 수량 (0 초과 처음 수량 이하, count는 정수, amount는 소수 가능)
    - remaining_level: 지금 남은 양 (amount 재료, many / half / little)
    - expected_expiry_date: 소비기한 직접 수정 (오늘 이후, manual로 바뀜)
    """

    is_opened = serializers.BooleanField(required=False)
    remaining_quantity = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    remaining_level = serializers.ChoiceField(choices=QUANTITY_LEVELS, required=False)
    expected_expiry_date = serializers.DateField(required=False)

    def validate(self, attrs):
        item = self.context["item"]
        ingredient = item.ingredient

        # 한 번에 한 종류만
        if len(attrs) != 1:
            raise serializers.ValidationError("한 번에 한 가지만 수정할 수 있어요.")

        # 어떤 수정인지와 값 (attrs에 하나뿐이므로 하나만 꺼냄)
        field, value = next(iter(attrs.items()))
        error = None

        if field == "is_opened":
            if not value:
                error = "개봉을 되돌릴 수는 없어요."
            elif ingredient.opened_days is None:
                error = f"{ingredient.ingredient_name}은(는) 개봉 처리를 하지 않는 재료예요."

        elif field == "remaining_quantity":
            # count는 개수, amount는 무게·부피를 직접 입력 (예: 저울로 잰 돼지고기 300g)
            if ingredient.quantity_mode == Ingredient.QuantityMode.PRESENCE:
                error = "수량으로 관리하는 재료가 아니에요."
            elif value <= 0:
                error = "남은 양이 0이 되면 '다 씀'을 눌러 주세요."
            elif value > item.initial_quantity:
                error = "처음 수량보다 많이 남을 수는 없어요."
            elif ingredient.quantity_mode == Ingredient.QuantityMode.COUNT and value % 1 != 0:
                error = "개수는 정수로 입력해 주세요."

        elif field == "remaining_level":
            if ingredient.quantity_mode != Ingredient.QuantityMode.AMOUNT:
                error = "남은 양 단계로 관리하는 재료가 아니에요."

        elif field == "expected_expiry_date":
            if value < timezone.localdate():
                error = "소비기한은 오늘 이후로 정해 주세요."

        if error:
            raise serializers.ValidationError({field: error})

        return {"field": field, "value": value}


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

    # 소비기한 표시 (기준 날짜는 뷰가 context로 넘긴 today, 없으면 오늘)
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


# 재고 이벤트 (상세의 변경 이력)
class InventoryEventSerializer(serializers.ModelSerializer):
    """
    재고 이벤트 1건을 상세 응답의 이력 형식으로 내보냅니다.
    revertible(처리 취소 가능 여부)은 INV-07 전까지 항상 False 입니다.
    """

    quantity_delta = serializers.SerializerMethodField()
    revertible = serializers.SerializerMethodField()

    class Meta:
        model = InventoryEvent
        fields = [
            "event_id",
            "event_type",
            "quantity_delta",
            "value_delta",
            "effective_date",
            "created_at",
            "revertible",
        ]

    # 수량 변화 (Decimal -> JSON 숫자)
    def get_quantity_delta(self, obj):
        return to_number(obj.quantity_delta)

    # 처리 취소 가능 여부 (INV-07에서 계산)
    def get_revertible(self, obj):
        return False


# 재고 상세 (목록 형식 + 상세 패널용 필드)
class InventoryItemDetailSerializer(InventoryItemSerializer):
    """
    재고 1건을 상세 패널 형식으로 내보냅니다.
    목록 형식(InventoryItemSerializer)을 상속해 필드를 더합니다.

    - status: 재고 상태 (active가 아닌 재고도 조회 가능, 명세 보완)
    - remaining_value: 남은 가치 (원)
    - opened_at: 개봉일
    - available_storages: 옮길 수 있는 보관 위치
    - has_opened_days: 개봉 개념이 있는 재료인지 (개봉 버튼 표시)
    - parent_item_id: 소분 전 원래 재고 (P1)
    - share_post_id: 연결된 나눔 글 (P1 전까지 null)
    - cancelable: 등록 취소 가능 여부
    - events: 변경 이력 (최신순)
    """

    remaining_value = serializers.SerializerMethodField()
    available_storages = serializers.SerializerMethodField()
    has_opened_days = serializers.SerializerMethodField()
    share_post_id = serializers.SerializerMethodField()
    cancelable = serializers.SerializerMethodField()
    events = InventoryEventSerializer(many=True, read_only=True)

    class Meta(InventoryItemSerializer.Meta):
        fields = InventoryItemSerializer.Meta.fields + [
            "status",
            "remaining_value",
            "opened_at",
            "available_storages",
            "has_opened_days",
            "parent_item_id",
            "share_post_id",
            "cancelable",
            "events",
        ]

    def get_remaining_value(self, obj):
        return calculate_remaining_value(obj)

    def get_available_storages(self, obj):
        return get_available_storages(obj.ingredient)

    def get_has_opened_days(self, obj):
        return obj.ingredient.opened_days is not None

    def get_share_post_id(self, obj):
        return None

    def get_cancelable(self, obj):
        return is_cancelable(obj)

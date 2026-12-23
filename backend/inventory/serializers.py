"""
재고 API의 입력 검증과 응답 형식을 모아 둔 파일입니다.
요청 값을 검사해서 서비스 함수가 바로 저장할 수 있는 모양으로 바꿉니다.
(v2: 재료와 넣은 날짜만)
"""

from django.utils import timezone
from rest_framework import serializers

from ingredients.models import Ingredient, IngredientGroup

from .models import InventoryItem
from .services import get_representative_ingredient

# 한 번에 추가할 수 있는 재료 수 (API 명세 INV-03)
MAX_ITEMS = 20


# 재료 직접 추가: 1건 검증
class InventoryItemCreateSerializer(serializers.Serializer):
    """
    재료 1건의 입력을 검증하고, 저장에 필요한 값으로 바꿉니다.
    정의하지 않은 필드(quantity, unit, price, storage 등)는 무시합니다.

    - group_id: 재료 그룹 ID (ingredient_id와 둘 중 하나, 그룹의 대표 표준 재료로 저장)
    - ingredient_id: 표준 재료 ID (group_id와 둘 중 하나)
    - purchase_date: 넣은 날짜 (생략하면 오늘, 미래 불가)
    """

    # 필드 정의: 형식 검사
    group_id = serializers.PrimaryKeyRelatedField(
        queryset=IngredientGroup.objects.all(),
        source="group",
        required=False,
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )
    ingredient_id = serializers.PrimaryKeyRelatedField(
        queryset=Ingredient.objects.select_related("group"),
        source="ingredient",  # 검증 후 validated_data에는 "ingredient"(객체)로 들어감
        required=False,
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )
    purchase_date = serializers.DateField(required=False)

    # 재료(그룹·표준 재료 중 하나)와 넣은 날짜 검사
    def validate(self, attrs):
        group = attrs.get("group")
        ingredient = attrs.get("ingredient")

        if (group is None) == (ingredient is None):
            raise serializers.ValidationError(
                {"group_id": "재료 그룹과 표준 재료 중 하나만 보내 주세요."}
            )

        # group_id로 오면 그룹의 대표 표준 재료로 저장
        if group is not None:
            ingredient = get_representative_ingredient(group)
            if ingredient is None:
                raise serializers.ValidationError({"group_id": "목록에 없는 재료예요."})

        today = timezone.localdate()
        purchase_date = attrs.get("purchase_date") or today
        if purchase_date > today:
            raise serializers.ValidationError(
                {"purchase_date": "넣은 날짜는 오늘 이후로 정할 수 없어요."}
            )

        # 서비스 함수가 받을 모양으로 정리
        return {"ingredient": ingredient, "purchase_date": purchase_date}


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


# 재고 응답 (내 재료 목록·재료 추가 결과 공용)
class InventoryItemSerializer(serializers.ModelSerializer):
    """
    재고 1건을 API 명세의 내 재료 형식으로 내보냅니다.
    먼저 쓸 재료 그룹과 나눔 중인 재고는 뷰가 한 번 계산해
    context["use_first_group_ids"], context["sharing_item_ids"]로 넘깁니다.
    """

    ingredient = serializers.SerializerMethodField()
    is_use_first = serializers.SerializerMethodField()
    is_sharing = serializers.SerializerMethodField()

    class Meta:
        model = InventoryItem
        fields = [
            "item_id",
            "ingredient",
            "purchase_date",
            "is_frozen",
            "is_use_first",
            "is_sharing",
            "created_at",
        ]

    # 재료 요약 (칩 묶음 제목용 분류, 그림 키 포함)
    def get_ingredient(self, obj):
        ingredient = obj.ingredient
        return {
            "ingredient_id": ingredient.ingredient_id,
            "ingredient_name": ingredient.ingredient_name,
            "group_id": ingredient.group.group_id,
            "group_name": ingredient.group.group_name,
            "category": ingredient.group.category,
            "icon": ingredient.group.icon,
        }

    # 먼저 쓸 재료 여부 (context가 없으면 False, 예: 재료 추가 응답)
    def get_is_use_first(self, obj):
        return obj.ingredient.group_id in self.context.get("use_first_group_ids", set())

    # 나눔 중 여부 (context가 없으면 False, 예: 재료 추가 응답)
    def get_is_sharing(self, obj):
        return obj.item_id in self.context.get("sharing_item_ids", set())


# 빈 칩 응답 (최근 14일 안에 다 쓴 재료 그룹)
class RecentlyUsedGroupSerializer(serializers.ModelSerializer):
    """
    빈 칩 1개를 내보냅니다. last_used_at은 서비스 함수가 annotate로 계산한 값입니다.
    """

    last_used_at = serializers.DateTimeField()

    class Meta:
        model = IngredientGroup
        fields = ["group_id", "group_name", "category", "icon", "last_used_at"]


# 재료 추가 응답의 재고 1건 (내 재료 형식 + 등록 이벤트 ID)
class CreatedInventoryItemSerializer(InventoryItemSerializer):
    """
    event_id는 create_inventory_items()가 붙여 둔 등록(created) 이벤트 ID입니다.
    빈 칩 추가를 되돌릴 때 POST /inventory-events/revert/에 보냅니다.
    """

    event_id = serializers.IntegerField(source="created_event_id", read_only=True)

    class Meta(InventoryItemSerializer.Meta):
        fields = [*InventoryItemSerializer.Meta.fields, "event_id"]


# 칩 끄기·1건 다 씀 요청 (재료 그룹 하나)
class GroupActionSerializer(serializers.Serializer):
    """
    - group_id: 재료 그룹 ID
    """

    group_id = serializers.PrimaryKeyRelatedField(
        queryset=IngredientGroup.objects.all(),
        source="group",
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )


# 얼림 표시·해제 요청
class GroupFrozenSerializer(GroupActionSerializer):
    """
    - group_id: 재료 그룹 ID
    - is_frozen: 얼렸으면 true, 녹였으면 false (필수)
    """

    is_frozen = serializers.BooleanField()


# 칩 처리 되돌리기 요청
class RevertEventsSerializer(serializers.Serializer):
    """
    - event_ids: 되돌릴 이벤트 ID 목록 (1개 이상, 중복 불가, 칩 끄기면 여러 개)
    """

    event_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1)

    def validate_event_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("같은 처리가 두 번 들어 있어요.")
        return value

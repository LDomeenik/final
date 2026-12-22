"""
요리 완료(REC-05) API의 입력 검증과 응답 형식입니다.
"""

from rest_framework import serializers

from .models import Recipe


# 요리 완료 요청
class RecipeCompletionCreateSerializer(serializers.Serializer):
    """
    - request_key: 중복 제출 방지 키 (UUID, 필수)
    - recipe_id: 완료한 레시피 (삭제된 레시피는 불가)
    - used_up_group_ids: 다 쓴 재료 그룹 ID 목록 (중복 불가, 비면 confirm_without_inventory 필요)
    - confirm_without_inventory: 재고 처리 없이 완료 기록만 저장할지 확인
    - impression_id: 추천에서 들어온 경우 추천 노출 번호 (맞지 않는 번호면 저장하지 않음)
    """

    request_key = serializers.UUIDField()
    recipe_id = serializers.PrimaryKeyRelatedField(
        queryset=Recipe.objects.filter(is_active=True),
        source="recipe",
        error_messages={"does_not_exist": "삭제되었거나 없는 레시피예요."},
    )
    used_up_group_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, default=list
    )
    confirm_without_inventory = serializers.BooleanField(required=False, default=False)
    impression_id = serializers.IntegerField(required=False, allow_null=True)

    def validate_used_up_group_ids(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("같은 재료가 두 번 들어 있어요.")
        return value

    # 다 쓴 재료가 없으면 "완료 기록만 저장" 확인이 있어야 함
    def validate(self, attrs):
        if not attrs["used_up_group_ids"] and not attrs["confirm_without_inventory"]:
            raise serializers.ValidationError(
                {"used_up_group_ids": "다 쓴 재료를 고르거나, 재료 없이 완료를 확인해 주세요."}
            )
        return attrs


# 완료 확인 화면의 재료 한 줄
class CompletionPreviewIngredientSerializer(serializers.Serializer):
    """
    get_completion_preview()가 만든 한 줄을 API 명세 형식으로 내보냅니다.
    """

    def to_representation(self, row):
        recipe_ingredient = row["recipe_ingredient"]
        return {
            "recipe_ingredient_id": recipe_ingredient.recipe_ingredient_id,
            "ingredient_name": recipe_ingredient.ingredient_name,
            "amount_text": recipe_ingredient.amount_text,
            "group_id": row["group"].group_id,
            "group_name": row["group"].group_name,
            "oldest_purchase_date": row["oldest_purchase_date"].isoformat(),
            "lot_cnt": row["lot_cnt"],
            "is_seasoning": row["is_seasoning"],
        }

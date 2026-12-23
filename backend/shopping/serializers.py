"""
장보기 메모 API의 요청 검증과 응답 모양입니다. (REC-08)
"""

from rest_framework import serializers

from ingredients.models import IngredientGroup

from .models import ShoppingMemo


# 메모 한 줄
class ShoppingMemoSerializer(serializers.ModelSerializer):
    # 재료 그룹 번호 (직접 입력한 물건이면 null)
    group_id = serializers.IntegerField(allow_null=True)

    class Meta:
        model = ShoppingMemo
        fields = ["memo_id", "group_id", "name", "is_done", "done_at", "created_at"]


# 다시 살 만한 재료 한 개
class RebuyGroupSerializer(serializers.ModelSerializer):
    last_used_at = serializers.DateTimeField()

    class Meta:
        model = IngredientGroup
        fields = ["group_id", "group_name", "last_used_at"]


# 추가 요청
class ShoppingMemoCreateSerializer(serializers.Serializer):
    """
    - group_id: 재료 그룹 ID (name과 둘 중 하나)
    - name: 직접 입력한 이름, 1~50자 (group_id와 둘 중 하나)
    """

    group_id = serializers.PrimaryKeyRelatedField(
        queryset=IngredientGroup.objects.all(),
        source="group",
        required=False,
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )
    name = serializers.CharField(
        max_length=50,
        required=False,
        error_messages={
            "blank": "살 것을 입력해 주세요.",
            "max_length": "50자까지 입력할 수 있어요.",
        },
    )

    # 이어진 공백은 하나로 (같은 이름이 띄어쓰기 때문에 따로 쌓이지 않게)
    def validate_name(self, value):
        return " ".join(value.split())

    def validate(self, attrs):
        if ("group" in attrs) == ("name" in attrs):
            raise serializers.ValidationError(
                {"name": "재료를 고르거나 이름을 입력해 주세요. (둘 중 하나)"}
            )
        return attrs


# 샀음 표시 요청
class ShoppingMemoUpdateSerializer(serializers.Serializer):
    is_done = serializers.BooleanField()

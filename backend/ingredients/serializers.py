"""
재료 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from inventory.services import get_available_storages

from .models import Ingredient, IngredientGroup


# 표준 재료 자동완성 query string 검증
class IngredientQuerySerializer(serializers.Serializer):
    """
    - q: 재료명 검색어 (앞뒤 공백 제거, 50자 이하)
    - group_id: 재료 그룹 식별자 (그룹의 표준 재료 전체)
    둘 중 하나는 있어야 합니다.
    """

    q = serializers.CharField(required=False, max_length=50)
    group_id = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        if "q" not in attrs and "group_id" not in attrs:
            raise serializers.ValidationError("q 또는 group_id 중 하나는 필요해요.")
        return attrs


# 표준 재료 담당
class IngredientSerializer(serializers.ModelSerializer):
    group = serializers.SerializerMethodField()
    available_storages = serializers.SerializerMethodField()

    class Meta:
        model = Ingredient
        fields = [
            "ingredient_id",
            "ingredient_name",
            "group",
            "default_storage",
            "available_storages",
            "quantity_mode",
            "default_unit",
        ]

    def get_group(self, obj):
        return {
            "group_id": obj.group.group_id,
            "group_name": obj.group.group_name,
            "icon": obj.group.icon,
        }

    def get_available_storages(self, obj):
        return get_available_storages(obj)


# 재료 그룹 목록 query string 검증
class IngredientGroupQuerySerializer(serializers.Serializer):
    """
    - q: 그룹명 검색어 (선택)
    - featured: true면 시작 화면 기본 칩만 (선택)
    """

    q = serializers.CharField(required=False, max_length=50)
    featured = serializers.BooleanField(required=False)


# 재료 그룹 응답
class IngredientGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = IngredientGroup
        fields = [
            "group_id",
            "group_name",
            "category",
            "icon",
        ]

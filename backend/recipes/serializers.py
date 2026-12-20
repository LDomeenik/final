"""
레시피 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from .models import Recipe

# 공공 레시피의 요리 종류 (기타는 화면 버튼에는 없음)
DISH_TYPES = ["밥", "국&찌개", "반찬", "일품", "후식", "기타"]

# 출처 필터 (all은 거르지 않음)
SOURCES = ["all", "public", "user"]


# 레시피 목록 query string 검증
class RecipeQuerySerializer(serializers.Serializer):
    """
    - q: 검색어 (앞뒤 공백 제거, 50자 이하, 비어 있으면 전체 목록)
    - dish_type: 요리 종류 (없으면 전체)
    - source: 출처 (all / public / user, 기본값: all)
    page는 RecipePagination이 확인합니다.
    """

    q = serializers.CharField(required=False, allow_blank=True, max_length=50)
    dish_type = serializers.ChoiceField(choices=DISH_TYPES, required=False)
    source = serializers.ChoiceField(choices=SOURCES, default="all")


# 레시피 목록 카드 한 장
class RecipeListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recipe
        fields = [
            "recipe_id",
            "recipe_name",
            "image_url",
            "dish_type",
            "source",
        ]

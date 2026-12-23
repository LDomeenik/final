"""
레시피 API의 요청 검증과 응답 모양입니다.
"""

from rest_framework import serializers

from common.uploads import get_image_url

from .models import Recipe, RecipeIngredient

# 공공 레시피의 요리 종류 (기타는 화면 버튼에는 없음)
DISH_TYPES = ["밥", "국&찌개", "반찬", "일품", "후식", "기타"]

# 출처 필터 (all은 거르지 않음, favorite: 내가 좋아요를 누른 레시피)
SOURCES = ["all", "public", "user", "favorite"]

# 정렬 (relevance: 기본, owned_ratio: 보유 비율 높은 순, owned_cnt: 보유 재료가 많은 순)
SORTS = ["relevance", "owned_ratio", "owned_cnt"]


# 저장된 사진 값 → 화면에서 쓰는 주소
def get_recipe_image_url(value, request):
    """
    공공 레시피는 외부 주소, 사용자 레시피는 업로드 경로가 저장되어 있습니다.
    """

    if value and value.startswith("http"):
        return value
    return get_image_url(value, request)


# 레시피 목록 query string 검증
class RecipeQuerySerializer(serializers.Serializer):
    """
    - q: 검색어 (앞뒤 공백 제거, 50자 이하, 비어 있으면 전체 목록)
    - dish_type: 요리 종류 (없으면 전체)
    - source: 출처 (all / public / user / favorite, 기본값: all)
    - sort: 정렬 (relevance / owned_ratio / owned_cnt, 기본값: relevance)
    page는 RecipePagination이 확인합니다.
    """

    q = serializers.CharField(required=False, allow_blank=True, max_length=50)
    dish_type = serializers.ChoiceField(choices=DISH_TYPES, required=False)
    source = serializers.ChoiceField(choices=SOURCES, default="all")
    sort = serializers.ChoiceField(choices=SORTS, default="relevance")


# 레시피 목록 카드 한 장
class RecipeListSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    # annotate_owned가 붙인 값, 비회원은 붙이지 않으므로 null
    owned_cnt = serializers.IntegerField(read_only=True, default=None)
    total_cnt = serializers.IntegerField(read_only=True, default=None)

    # annotate_likes가 붙인 값
    like_cnt = serializers.IntegerField(read_only=True)
    is_liked = serializers.BooleanField(read_only=True)

    class Meta:
        model = Recipe
        fields = [
            "recipe_id",
            "recipe_name",
            "image_url",
            "dish_type",
            "source",
            "owned_cnt",
            "total_cnt",
            "like_cnt",
            "is_liked",
        ]

    def get_image_url(self, recipe):
        return get_recipe_image_url(recipe.image_url, self.context["request"])


# 레시피 상세의 재료 한 줄
class RecipeIngredientSerializer(serializers.ModelSerializer):
    # view가 붙인 값 (owned / missing / unknown), 비회원은 붙이지 않으므로 null
    owned_status = serializers.CharField(read_only=True, default=None)

    class Meta:
        model = RecipeIngredient
        fields = [
            "recipe_ingredient_id",
            "section",
            "ingredient_name",
            "amount_text",
            "group_id",
            "is_seasoning",
            "is_optional",
            "owned_status",
        ]


# 레시피 상세 (API 명세의 GET /recipes/{recipe_id}/ 응답 모양)
class RecipeDetailSerializer(serializers.ModelSerializer):
    # 공공 레시피는 작성자가 없어 null
    author = serializers.CharField(source="author.nickname", read_only=True, default=None)
    ingredients = RecipeIngredientSerializer(many=True, read_only=True)

    image_url = serializers.SerializerMethodField()
    steps = serializers.SerializerMethodField()

    # 사용자 레시피면 view가 붙임 (공유한 글 번호), 공공 레시피는 null
    feed_post_id = serializers.IntegerField(read_only=True, default=None)
    # 추천에서 들어왔을 때만 view가 붙임 {impression_id, reason}, 아니면 null
    recommendation = serializers.JSONField(read_only=True, default=None)

    # view가 붙인 값, 비회원은 붙이지 않으므로 null과 false
    owned_cnt = serializers.IntegerField(read_only=True, default=None)
    total_cnt = serializers.IntegerField(read_only=True, default=None)
    can_complete = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = Recipe
        fields = [
            "recipe_id",
            "recipe_name",
            "source",
            "author",
            "feed_post_id",
            "dish_type",
            "cooking_method",
            "servings",
            "image_url",
            "tip",
            "is_active",
            "ingredients",
            "steps",
            "recommendation",
            "owned_cnt",
            "total_cnt",
            "can_complete",
        ]

    def get_image_url(self, recipe):
        return get_recipe_image_url(recipe.image_url, self.context["request"])

    def get_steps(self, recipe):
        steps = []
        for step in recipe.steps:
            image_url = get_recipe_image_url(step.get("image_url"), self.context["request"])
            steps.append({**step, "image_url": image_url})
        return steps

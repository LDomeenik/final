"""
레시피 API입니다. (REC-04)
"""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny

from .models import Recipe
from .pagination import RecipePagination
from .serializers import RecipeListSerializer, RecipeQuerySerializer
from .services import search_recipes


# 레시피 목록 (첫 화면, 비회원도 볼 수 있음)
@api_view(["GET"])
@permission_classes([AllowAny])
def recipe_list(request):
    """
    - q: 메뉴명이나 재료가 맞는 레시피만, 메뉴명에 맞은 레시피 먼저
    - dish_type: 요리 종류가 같은 레시피만
    - source: public이면 공공, user면 사용자 레시피만
    - page: 페이지 번호 (12개씩)
    """

    # query string 검증
    query = RecipeQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    q = query.validated_data.get("q")
    dish_type = query.validated_data.get("dish_type")
    source = query.validated_data["source"]

    # 임베딩·원본 응답처럼 큰 컬럼은 목록에 필요 없어서 카드에 쓰는 컬럼만 조회
    recipes = (
        Recipe.objects.filter(is_active=True)
        .only("recipe_id", "recipe_name", "image_url", "dish_type", "source")
        .order_by("recipe_id")
    )

    if dish_type is not None:
        recipes = recipes.filter(dish_type=dish_type)

    if source != "all":
        recipes = recipes.filter(source=source)
    if q:
        recipes = search_recipes(recipes, q)

    # 페이지 나누기 (없는 페이지면 404)
    paginator = RecipePagination()
    page = paginator.paginate_queryset(recipes, request)
    serializer = RecipeListSerializer(page, many=True)
    return paginator.get_paginated_response(serializer.data)

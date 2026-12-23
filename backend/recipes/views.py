"""
레시피 API입니다. (REC-03, REC-04)
"""

from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from inventory.services import get_owned_group_ids

from .models import Recipe, RecipeLike
from .pagination import RecipePagination
from .recommendation_services import find_impression
from .serializers import RecipeDetailSerializer, RecipeListSerializer, RecipeQuerySerializer
from .services import (
    annotate_likes,
    annotate_owned,
    check_recipe_visible,
    search_recipes,
    set_owned_status,
    visible_recipe_condition,
)


# 레시피 목록 (첫 화면, 비회원도 볼 수 있음)
@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def recipe_list(request):
    """
    - q: 메뉴명이나 재료가 맞는 레시피만, 메뉴명에 맞은 레시피 먼저
    - dish_type: 요리 종류가 같은 레시피만
    - source: public이면 공공, user면 사용자 레시피만 (사용자 레시피는 최근에 올린 것 먼저),
      favorite이면 내가 좋아요를 누른 레시피만 (비회원은 401)
    - sort: owned_ratio면 보유 비율 높은 순, owned_cnt면 보유 재료가 많은 순 (비회원은 기본 정렬)
    - page: 페이지 번호 (12개씩)
    비공개 계정이 공유한 레시피는 본인과 승인된 팔로워에게만 보입니다.
    """

    # query string 검증
    query = RecipeQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    q = query.validated_data.get("q")
    dish_type = query.validated_data.get("dish_type")
    source = query.validated_data["source"]
    sort = query.validated_data["sort"]

    # 임베딩·원본 응답처럼 큰 컬럼은 목록에 필요 없어서 카드에 쓰는 컬럼만 조회
    recipes = (
        Recipe.objects.filter(visible_recipe_condition(request.user), is_active=True)
        .only("recipe_id", "recipe_name", "image_url", "dish_type", "source")
        .order_by("recipe_id")
    )

    if dish_type is not None:
        recipes = recipes.filter(dish_type=dish_type)

    recipes = annotate_likes(recipes, request.user)
    if source == "favorite":
        if not request.user.is_authenticated:
            raise NotAuthenticated()
        recipes = recipes.filter(is_liked=True)
    elif source != "all":
        recipes = recipes.filter(source=source)
    if source == Recipe.Source.USER:
        recipes = recipes.order_by("-recipe_id")

    if q:
        recipes = search_recipes(recipes, q)

    # 내 재료 N/M은 로그인한 사용자에게만
    if request.user.is_authenticated:
        recipes = annotate_owned(recipes, get_owned_group_ids(request.user))
        if sort == "owned_ratio":
            # 비율이 같으면 가진 재료가 많은 레시피 먼저, 셀 재료가 없는 레시피는 맨 뒤
            recipes = recipes.order_by(
                F("owned_ratio").desc(nulls_last=True),
                "-owned_cnt",
                "recipe_id",
            )
        elif sort == "owned_cnt":
            # 가진 재료 수가 같으면 부족한 재료가 적은 레시피 먼저
            recipes = recipes.order_by("-owned_cnt", "total_cnt", "recipe_id")

    # 페이지 나누기 (없는 페이지면 404)
    paginator = RecipePagination()
    page = paginator.paginate_queryset(recipes, request)
    serializer = RecipeListSerializer(page, many=True, context={"request": request})
    return paginator.get_paginated_response(serializer.data)


# 레시피 상세 (비회원도 볼 수 있음)
@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def recipe_detail(request, recipe_id):
    """
    - recipe_id: 레시피 번호 (없는 번호면 404)
    - impression_id: 추천 노출 번호 (query string, 추천에서 들어온 경우만)
    비공개 계정이 공유한 레시피는 본인과 승인된 팔로워만 볼 수 있습니다. (아니면 403)
    비활성 레시피도 is_active=false로 내용과 함께 응답합니다. (화면에서 "삭제된 레시피예요")
    """

    # 임베딩·원본 응답은 화면에 필요 없는 큰 컬럼이라 빼고, 작성자와 재료는 같이 조회
    recipes = (
        Recipe.objects.defer("embedding", "raw_payload")
        .select_related("author")
        .prefetch_related("ingredients")
    )

    # 내 재료 N/M은 로그인한 사용자에게만 (목록과 같은 계산이라 숫자가 같음)
    if request.user.is_authenticated:
        owned_group_ids = get_owned_group_ids(request.user)
        recipes = annotate_owned(recipes, owned_group_ids)

    recipe = get_object_or_404(recipes, recipe_id=recipe_id)
    check_recipe_visible(request.user, recipe)

    # 사용자 레시피는 공유한 글로 갈 수 있게 글 번호를 붙임 (글을 지웠으면 없음)
    if recipe.source == Recipe.Source.USER:
        shared = recipe.feed_details.filter(
            feed_type="recipe", post__is_deleted=False, post__author=recipe.author
        ).first()
        if shared is not None:
            recipe.feed_post_id = shared.post_id

    # 재료마다 보유 여부를 붙이고, 삭제된 레시피는 요리 완료를 막음
    if request.user.is_authenticated:
        set_owned_status(recipe.ingredients.all(), owned_group_ids)
        recipe.can_complete = recipe.is_active

        # 추천에서 들어왔으면 추천 이유를 붙임 (번호가 잘못돼도 상세는 그대로 보여 줌)
        impression_id = request.query_params.get("impression_id", "")
        if impression_id.isdecimal():
            impression = find_impression(request.user, impression_id, recipe)
            if impression is not None:
                recipe.recommendation = {
                    "impression_id": impression.impression_id,
                    "reason": impression.reason,
                }

    serializer = RecipeDetailSerializer(recipe, context={"request": request})
    return Response(serializer.data)


# 좋아요 누르기 (POST) · 취소 (DELETE), /recipes/{recipe_id}/like/
@api_view(["POST", "DELETE"])
def recipe_like(request, recipe_id):
    """
    같은 요청을 여러 번 보내도 결과가 같고, 처리한 뒤의 현재 상태를 응답합니다.
    없거나 삭제된 레시피는 404, 비공개 계정의 레시피는 403입니다.
    """

    recipe = get_object_or_404(Recipe, recipe_id=recipe_id, is_active=True)
    check_recipe_visible(request.user, recipe)
    if request.method == "POST":
        RecipeLike.objects.get_or_create(recipe=recipe, user=request.user)
    else:
        RecipeLike.objects.filter(recipe=recipe, user=request.user).delete()

    return Response({"is_liked": request.method == "POST", "like_cnt": recipe.likes.count()})

"""
요리 완료 API입니다. (REC-05)
요청 검증은 completion_serializers, 저장·계산은 completion_services에 맡깁니다.
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from scores.badge_services import award_badges, summarize_awarded

from .completion_serializers import (
    CompletionPreviewIngredientSerializer,
    RecipeCompletionCreateSerializer,
)
from .completion_services import build_completion_result, complete_recipe, get_completion_preview
from .models import Recipe
from .recommendation_services import find_impression
from .services import check_recipe_visible


# 완료 확인 화면 데이터 (GET /recipes/{recipe_id}/completion-preview/)
@api_view(["GET"])
def completion_preview(request, recipe_id):
    recipe = get_object_or_404(
        Recipe.objects.filter(is_active=True).prefetch_related("ingredients__group"),
        recipe_id=recipe_id,
    )
    check_recipe_visible(request.user, recipe)
    rows = get_completion_preview(request.user, recipe)

    # 추천에서 들어온 경우: 내 노출이고 레시피도 같을 때만 번호를 돌려줌
    impression = None
    impression_id = request.query_params.get("impression_id", "")
    if impression_id.isdecimal():
        impression = find_impression(request.user, impression_id, recipe)

    return Response(
        {
            "recipe_id": recipe.recipe_id,
            "recipe_name": recipe.recipe_name,
            "impression_id": impression.impression_id if impression else None,
            "ingredients": CompletionPreviewIngredientSerializer(rows, many=True).data,
        }
    )


# 요리 완료 (POST /recipe-completions/, 같은 request_key면 처음 결과를 200으로)
@api_view(["POST"])
def recipe_completion_create(request):
    serializer = RecipeCompletionCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    check_recipe_visible(request.user, data["recipe"])

    # 추천 노출이 맞지 않아도 요리 완료는 그대로 저장
    impression = None
    if data.get("impression_id") is not None:
        impression = find_impression(request.user, data["impression_id"], data["recipe"])

    completion, created = complete_recipe(
        request.user,
        data["recipe"],
        data["used_up_group_ids"],
        data["request_key"],
        impression=impression,
    )

    # 뱃지는 완료를 저장한 뒤에 따로 (저장된 기록으로 판정하므로 같은 키 재요청이어도 한 번만 받음)
    badges = award_badges(request.user)

    return Response(
        build_completion_result(completion, summarize_awarded(badges)),
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )

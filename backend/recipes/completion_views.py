"""
요리 완료 API입니다. (REC-05)
요청 검증은 completion_serializers, 저장·계산은 completion_services에 맡깁니다.
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .completion_serializers import (
    CompletionPreviewIngredientSerializer,
    RecipeCompletionCreateSerializer,
)
from .completion_services import build_completion_result, complete_recipe, get_completion_preview
from .models import Recipe


# 완료 확인 화면 데이터 (GET /recipes/{recipe_id}/completion-preview/)
@api_view(["GET"])
def completion_preview(request, recipe_id):
    recipe = get_object_or_404(
        Recipe.objects.filter(is_active=True).prefetch_related("ingredients__group"),
        recipe_id=recipe_id,
    )
    rows = get_completion_preview(request.user, recipe)

    impression_id = request.query_params.get("impression_id")
    return Response(
        {
            "recipe_id": recipe.recipe_id,
            "recipe_name": recipe.recipe_name,
            "impression_id": int(impression_id) if impression_id else None,
            "ingredients": CompletionPreviewIngredientSerializer(rows, many=True).data,
        }
    )


# 요리 완료 (POST /recipe-completions/, 같은 request_key면 처음 결과를 200으로)
@api_view(["POST"])
def recipe_completion_create(request):
    serializer = RecipeCompletionCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    completion, created = complete_recipe(
        request.user, data["recipe"], data["used_up_group_ids"], data["request_key"]
    )

    return Response(
        build_completion_result(completion),
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )

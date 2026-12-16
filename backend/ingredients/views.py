"""
재료 API입니다. (ADM-01)
"""

from django.contrib.postgres.search import TrigramSimilarity
from django.db.models import Q
from django.db.models.functions import Collate
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Ingredient, IngredientGroup
from .serializers import (
    IngredientGroupQuerySerializer,
    IngredientGroupSerializer,
    IngredientQuerySerializer,
    IngredientSerializer,
)

# pg_trgm 기본 기준값과 같음. 띄어쓰기가 다른 검색어("저지방 우유")를 잡는 용도
SIMILARITY_THRESHOLD = 0.3


# 표준 재료 자동완성 (INV-02·INV-03, 가입 직후 재료 넣기)
@api_view(["GET"])
def ingredient_list(request):
    """
    - q: 이름에 포함되거나 유사도가 기준 이상인 재료를 유사도 높은 순으로
    - group_id: 그룹의 표준 재료 전체를 이름순으로
    """

    # query string 검증 (둘 다 없으면 400)
    query = IngredientQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    q = query.validated_data.get("q")
    group_id = query.validated_data.get("group_id")

    # 응답에 그룹 정보가 들어가므로 그룹을 함께 조회 (한글 가나다순)
    ingredients = Ingredient.objects.select_related("group").order_by(
        Collate("ingredient_name", "C")
    )

    if group_id is not None:
        ingredients = ingredients.filter(group_id=group_id)

    if q is not None:
        # 한 두 글자 검색어("파")는 유사도가 0이라 포함 검색으로 잡고, 정렬만 유사도로
        ingredients = (
            ingredients.annotate(
                similarity=TrigramSimilarity("ingredient_name", q),
            )
            .filter(
                Q(ingredient_name__icontains=q) | Q(similarity__gte=SIMILARITY_THRESHOLD),
            )
            .order_by("-similarity", Collate("ingredient_name", "C"))
        )

    return Response({"results": IngredientSerializer(ingredients, many=True).data})


# 재료 그룹 목록·검색 (비회원 시작 화면 재료 칩, REC-07)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def ingredient_group_list(request):
    """
    - featured=true: 시작 화면 기본 칩만
    - q: 이름에 포함되거나 유사도가 기준 이상인 그룹을 유사도 높은 순으로
    - 둘 다 없으면 전체 그룹 (분류·이름순)
    """

    # query string 검증
    query = IngredientGroupQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    q = query.validated_data.get("q")
    featured = query.validated_data.get("featured")

    # DB 기본 정렬(en_US)은 한글이 가나다순이 아니라서 글자 코드 순서(C)로
    groups = IngredientGroup.objects.order_by(Collate("category", "C"), Collate("group_name", "C"))

    if featured:
        groups = groups.filter(is_featured=True)

    if q is not None:
        groups = (
            groups.annotate(
                similarity=TrigramSimilarity("group_name", q),
            )
            .filter(
                Q(group_name__icontains=q) | Q(similarity__gte=SIMILARITY_THRESHOLD),
            )
            .order_by("-similarity", Collate("group_name", "C"))
        )

    return Response({"results": IngredientGroupSerializer(groups, many=True).data})

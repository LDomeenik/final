"""
재료 API입니다. (ADM-01)
"""

from django.contrib.postgres.search import TrigramSimilarity
from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Ingredient
from .serializers import IngredientQuerySerializer, IngredientSerializer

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

    # 응답에 그룹 정보가 들어가므로 그룹을 함께 조회
    ingredients = Ingredient.objects.select_related("group")

    if group_id is not None:
        ingredients = ingredients.filter(group_id=group_id)

    if q is not None:
        # 한 두 글자 검색어("파")는 유사도가 0이라 포함 검색으로 잡고, 정렬만 유사도로
        ingredients = ingredients.annotate(
            similarity = TrigramSimilarity("ingredient_name", q),
        ).filter(
            Q(ingredient_name__icontains=q) | Q(similarity__gte=SIMILARITY_THRESHOLD),
        ).order_by("-similarity", "ingredient_name")

    return Response({"results": IngredientSerializer(ingredients, many=True).data})
    
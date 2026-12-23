"""
레시피 추천 API입니다. (REC-01, REC-06)
요청 검증은 recommendation_serializers, 검색·저장은 recommendation_services에 맡깁니다.
"""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from .models import RecommendationImpression
from .recommendation_serializers import RecommendationCreateSerializer
from .recommendation_services import build_recommendation_result, create_recommendation


# 추천 요청 (POST /recommendations/, 요청·후보·노출을 기록하므로 POST)
@api_view(["POST"])
def recommendation_create(request):
    serializer = RecommendationCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    recommendation, impressions = create_recommendation(
        request.user,
        serializer.validated_data["trigger"],
        serializer.validated_data["query"],
        serializer.validated_data["picked_groups"],
    )
    return Response(build_recommendation_result(recommendation, impressions))


# 추천 클릭 기록 (POST /recommendations/impressions/{impression_id}/click/)
@api_view(["POST"])
def impression_click(request, impression_id):
    """
    추천에서 상세로 들어왔음을 기록합니다. 여러 번 불러도 결과가 같습니다.
    없는 노출과 남의 노출은 구분하지 않고 404로 응답합니다.
    """
    impressions = RecommendationImpression.objects.filter(
        impression_id=impression_id, user=request.user
    )
    updated_cnt = impressions.update(is_clicked=True)
    if updated_cnt == 0:
        raise NotFound()

    return Response(status=status.HTTP_204_NO_CONTENT)

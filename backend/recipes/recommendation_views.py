"""
레시피 추천 API입니다. (REC-01)
요청 검증은 recommendation_serializers, 검색·저장은 recommendation_services에 맡깁니다.
"""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from .recommendation_serializers import RecommendationCreateSerializer
from .recommendation_services import build_recommendation_result, create_recommendation


# 추천 요청 (POST /recommendations/, 요청·후보·노출을 기록하므로 POST)
@api_view(["POST"])
def recommendation_create(request):
    serializer = RecommendationCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    recommendation, impressions = create_recommendation(
        request.user, serializer.validated_data["trigger"]
    )
    return Response(build_recommendation_result(recommendation, impressions))

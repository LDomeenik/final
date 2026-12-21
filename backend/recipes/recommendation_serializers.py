"""
레시피 추천(REC-01) API의 입력 검증입니다.
"""

from rest_framework import serializers

# 지금 받는 요청 경로 (query는 한 문장 요청을 붙일 때 추가)
TRIGGERS = ["home", "refresh"]


# 추천 요청
class RecommendationCreateSerializer(serializers.Serializer):
    """
    - trigger: home(자동 추천) / refresh(새로 추천 받기), 기본값: home
    """

    trigger = serializers.ChoiceField(choices=TRIGGERS, default="home")

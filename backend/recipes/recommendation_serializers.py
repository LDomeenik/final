"""
레시피 추천(REC-01) API의 입력 검증입니다.
"""

from rest_framework import serializers

# 지금 받는 요청 경로 (특정 재료 추천 ingredient는 REC-06 때 추가)
TRIGGERS = ["home", "refresh", "query"]


# 추천 요청
class RecommendationCreateSerializer(serializers.Serializer):
    """
    - trigger: home(자동 추천) / refresh(새로 추천 받기) / query(한 문장 요청), 기본값: home
    - query: 요청 문장 1~100자 (trigger가 query일 때 필수, 앞뒤 공백은 뺌)
    """

    trigger = serializers.ChoiceField(choices=TRIGGERS, default="home")
    query = serializers.CharField(required=False, max_length=100)

    def validate(self, attrs):
        if attrs["trigger"] == "query":
            if "query" not in attrs:
                raise serializers.ValidationError({"query": ["요청 문장을 입력해 주세요."]})
        else:
            # 자동 추천에 딸려 온 요청 문장은 쓰지 않음
            attrs["query"] = None
        return attrs

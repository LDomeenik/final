"""
레시피 추천(REC-01) API의 입력 검증입니다.
"""

from rest_framework import serializers

from ingredients.models import IngredientGroup

# 받는 요청 경로
TRIGGERS = ["home", "refresh", "query", "ingredient"]

# 한 번에 고를 수 있는 재료 수
MAX_PICKED_GROUPS = 10


# 추천 요청
class RecommendationCreateSerializer(serializers.Serializer):
    """
    - trigger: home(자동 추천) / refresh(새로 추천 받기) / query(한 문장 요청)
      / ingredient(고른 재료로 추천), 기본값: home
    - query: 요청 문장 1~100자 (trigger가 query일 때 필수, 앞뒤 공백은 뺌)
    - group_ids: 고른 재료 그룹 1~10개 (trigger가 ingredient일 때 필수),
      통과하면 picked_groups에 고른 순서대로 객체로 담김 (겹친 번호는 한 번만)
    """

    trigger = serializers.ChoiceField(choices=TRIGGERS, default="home")
    query = serializers.CharField(required=False, max_length=100)
    group_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        allow_empty=False,
        max_length=MAX_PICKED_GROUPS,
        error_messages={
            "empty": "재료를 선택해 주세요.",
            "max_length": "재료는 {max_length}개까지 고를 수 있어요.",
        },
    )

    def validate_group_ids(self, value):
        ids = list(dict.fromkeys(value))
        groups = IngredientGroup.objects.in_bulk(ids)
        if len(groups) != len(ids):
            raise serializers.ValidationError("재료를 다시 선택해 주세요.")
        return [groups[group_id] for group_id in ids]

    def validate(self, attrs):
        if attrs["trigger"] == "query":
            if "query" not in attrs:
                raise serializers.ValidationError({"query": ["요청 문장을 입력해 주세요."]})
        else:
            # 자동 추천에 딸려 온 요청 문장은 쓰지 않음
            attrs["query"] = None

        if attrs["trigger"] == "ingredient":
            if "group_ids" not in attrs:
                raise serializers.ValidationError({"group_ids": ["재료를 선택해 주세요."]})
            attrs["picked_groups"] = attrs["group_ids"]
        else:
            attrs["picked_groups"] = None
        return attrs

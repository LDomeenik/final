"""
레시피를 앱 안의 사람에게 보내는 API입니다. (REC-09, 로그인 필요)
"""

from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from community.serializers import AuthorSerializer

from .share_services import get_sharable_recipe, get_share_targets, share_recipe

MAX_SHARE_USERS = 20  # 한 번에 보낼 수 있는 사람 수


# 받을 수 있는 사람 한 명
class ShareTargetSerializer(AuthorSerializer):
    def to_representation(self, user):
        return {**super().to_representation(user), "is_sent": user.is_sent}


# 보내기 요청
class RecipeShareSerializer(serializers.Serializer):
    user_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=MAX_SHARE_USERS,
        error_messages={
            "empty": "보낼 사람을 골라 주세요.",
            "max_length": "한 번에 {max_length}명까지 보낼 수 있어요.",
        },
    )


# 받을 수 있는 사람 (GET) · 보내기 (POST), /recipes/{recipe_id}/share/
@api_view(["GET", "POST"])
def recipe_share(request, recipe_id):
    recipe = get_sharable_recipe(request.user, recipe_id)
    if request.method == "GET":
        targets = get_share_targets(request.user, recipe)
        serializer = ShareTargetSerializer(targets, many=True, context={"request": request})
        return Response({"results": serializer.data})

    serializer = RecipeShareSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    sent_cnt = share_recipe(request.user, recipe, serializer.validated_data["user_ids"])
    return Response({"sent_cnt": sent_cnt})

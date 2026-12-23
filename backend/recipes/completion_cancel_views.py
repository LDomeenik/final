"""
요리 완료 취소 API입니다. (INV-07)
계산과 저장은 completion_cancel_services에 맡깁니다.
"""

from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .completion_cancel_services import (
    cancel_completion,
    get_cancellable_completions,
    preview_cancel,
)


# 취소할 수 있는 요리 한 줄
class CancellableCompletionSerializer(serializers.Serializer):
    completion_id = serializers.IntegerField()
    recipe_id = serializers.IntegerField()
    recipe_name = serializers.CharField(source="recipe.recipe_name")
    created_at = serializers.DateTimeField()
    revertible_until = serializers.DateTimeField()


# 취소 요청
class CompletionRevertSerializer(serializers.Serializer):
    """
    - delete_posts: 연결한 자랑 글도 삭제되는 것을 확인했는지 (글이 없으면 보내지 않아도 됨)
    """

    delete_posts = serializers.BooleanField(required=False, default=False)


# 지금 취소할 수 있는 요리 (GET /recipe-completions/recent/, 24시간 안이라 나누지 않고 전부)
@api_view(["GET"])
def cancellable_completion_list(request):
    completions = get_cancellable_completions(request.user)
    return Response({"results": CancellableCompletionSerializer(completions, many=True).data})


# 요리 완료 취소 (GET: 무엇이 바뀌는지 미리 보기 / POST: 취소)
@api_view(["GET", "POST"])
def recipe_completion_revert(request, completion_id):
    if request.method == "GET":
        return Response(preview_cancel(request.user, completion_id))

    serializer = CompletionRevertSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    result = cancel_completion(
        request.user, completion_id, delete_posts=serializer.validated_data["delete_posts"]
    )
    return Response(result)

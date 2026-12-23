"""
장보기 메모 API입니다. (REC-08, 모두 내 메모만)
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from scores.badge_services import award_badges, summarize_awarded

from .models import ShoppingMemo
from .serializers import (
    RebuyGroupSerializer,
    ShoppingMemoCreateSerializer,
    ShoppingMemoSerializer,
    ShoppingMemoUpdateSerializer,
)
from .services import (
    DONE_LIMIT,
    add_memo,
    get_done_memos,
    get_rebuy_groups,
    get_todo_memos,
    set_memo_done,
)


# 장보기 메모 목록 (GET) / 추가 (POST)
@api_view(["GET", "POST"])
def shopping_memo_list(request):
    if request.method == "GET":
        user = request.user
        return Response(
            {
                "todo": ShoppingMemoSerializer(get_todo_memos(user), many=True).data,
                "done": ShoppingMemoSerializer(get_done_memos(user)[:DONE_LIMIT], many=True).data,
                "rebuy_groups": RebuyGroupSerializer(get_rebuy_groups(user), many=True).data,
            }
        )

    serializer = ShoppingMemoCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    memo, created = add_memo(request.user, **serializer.validated_data)
    # 이미 있던 메모면 200 (화면은 둘 다 "담았어요")
    return Response(
        ShoppingMemoSerializer(memo).data,
        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
    )


# 샀음 표시·해제 (PATCH) / 삭제 (DELETE), 남의 메모는 404
@api_view(["PATCH", "DELETE"])
def shopping_memo_detail(request, memo_id):
    memo = get_object_or_404(ShoppingMemo, memo_id=memo_id, user=request.user)

    if request.method == "DELETE":
        memo.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = ShoppingMemoUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    memo = set_memo_done(memo, serializer.validated_data["is_done"])
    data = ShoppingMemoSerializer(memo).data
    data["badges_earned"] = summarize_awarded(award_badges(request.user))
    return Response(data)

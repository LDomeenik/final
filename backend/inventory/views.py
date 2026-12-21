"""
재고 API입니다.
요청 검증은 serializers, 저장·계산은 services에 맡기고, 여기서는 흐름만 연결합니다.
"""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import (
    InventoryItemBulkCreateSerializer,
    InventoryItemSerializer,
    RecentlyUsedGroupSerializer,
)
from .services import (
    create_inventory_items,
    get_active_items,
    get_recently_used_groups,
    get_use_first_group_ids,
)


# 재고 목록 (GET: 내 재료 INV-04 / POST: 재료 직접 추가 INV-03)
@api_view(["GET", "POST"])
def inventory_item_list(request):
    # 내 재료 조회
    if request.method == "GET":
        items = list(get_active_items(request.user))

        # 먼저 쓸 재료는 한 번만 계산해서 모든 건이 같은 결과를 씀 (추천·점수와 같은 함수)
        context = {"use_first_group_ids": get_use_first_group_ids(request.user)}

        response_data = {
            "summary": {"total_count": len(items)},
            "results": InventoryItemSerializer(items, many=True, context=context).data,
            "recently_used": RecentlyUsedGroupSerializer(
                get_recently_used_groups(request.user), many=True
            ).data,
        }

        return Response(response_data)

    # 재료 직접 추가
    elif request.method == "POST":
        # 입력 검증 (오류면 400, fields에 items.1.purchase_date 형식)
        serializer = InventoryItemBulkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # 저장 (하나의 트랜잭션, 로그인한 사용자의 재고로)
        items = create_inventory_items(request.user, serializer.validated_data["items"])

        return Response(
            {"created_items": InventoryItemSerializer(items, many=True).data},
            status=status.HTTP_201_CREATED,
        )

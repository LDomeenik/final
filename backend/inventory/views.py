"""
재고 API입니다.
요청 검증은 serializers, 저장·계산은 services에 맡기고, 여기서는 흐름만 연결합니다.
"""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import InventoryItemBulkCreateSerializer, InventoryItemSerializer
from .services import create_inventory_items


# 재고 목록 (POST: 재료 직접 추가 INV-03 / GET: 냉장고 조회는 INV-04에서 추가)
@api_view(["POST"])
def inventory_item_list(request):
    # 입력 검증 (오류면 400, fields에 items.1.quantity 형식)
    serializer = InventoryItemBulkCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    # 저장 (하나의 트랜잭션, 로그인한 사용자의 재고로)
    items = create_inventory_items(request.user, serializer.validated_data["items"])

    return Response(
        {"created_items": InventoryItemSerializer(items, many=True).data},
        status=status.HTTP_201_CREATED,
    )

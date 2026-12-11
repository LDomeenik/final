"""
재고 API입니다.
요청 검증은 serializers, 저장·계산은 services에 맡기고, 여기서는 흐름만 연결합니다.
"""

from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import (
    InventoryItemBulkCreateSerializer,
    InventoryItemDetailSerializer,
    InventoryItemListQuerySerializer,
    InventoryItemSerializer,
)
from .services import (
    create_inventory_items,
    get_active_items,
    get_inventory_summary,
    get_user_item,
)


# 재고 목록 (GET: 냉장고 조회 INV-04 / POST: 재료 직접 추가 INV-03)
@api_view(["GET", "POST"])
def inventory_item_list(request):
    # 냉장고 조회
    if request.method == "GET":
        # query string 검증 (?storage=abc면 400)
        query = InventoryItemListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)

        # 기준 날짜는 한 번만 (목록과 요약이 같은 날짜로 계산되게)
        today = timezone.localdate()

        # 목록 (storage 필터는 목록에만 적용)
        items = get_active_items(request.user, storage=query.validated_data.get("storage"))

        # 요약 (필터와 상관없이 전체 기준)
        summary = get_inventory_summary(request.user, today)

        # 응답 본문
        response_data = {
            "summary": summary,
            "results": InventoryItemSerializer(items, many=True, context={"today": today}).data,
        }

        return Response(response_data)

    # 재료 직접 추가
    elif request.method == "POST":
        # 입력 검증 (오류면 400, fields에 items.1.quantity 형식)
        serializer = InventoryItemBulkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # 저장 (하나의 트랜잭션, 로그인한 사용자의 재고로)
        items = create_inventory_items(request.user, serializer.validated_data["items"])

        return Response(
            {"created_items": InventoryItemSerializer(items, many=True).data},
            status=status.HTTP_201_CREATED,
        )


# 재고 상세 (GET: 상세 조회 INV-05 / PATCH: 수정은 이후 추가)
@api_view(["GET"])
def inventory_item_detail(request, item_id):
    # 내 재고 한 건 (없거나 다른 사용자의 재고면 404)
    item = get_user_item(request.user, item_id=item_id)

    # 응답 (남은 일수 기준 날짜는 목록과 같은 방식으로 context에 담아 넘김)
    serializer = InventoryItemDetailSerializer(item, context={"today": timezone.localdate()})

    return Response(serializer.data)

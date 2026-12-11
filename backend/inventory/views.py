"""
재고 API입니다.
요청 검증은 serializers, 저장·계산은 services에 맡기고, 여기서는 흐름만 연결합니다.
"""

from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import InventoryEvent
from .serializers import (
    InventoryItemBulkCreateSerializer,
    InventoryItemDetailSerializer,
    InventoryItemListQuerySerializer,
    InventoryItemMoveSerializer,
    InventoryItemSerializer,
    InventoryItemUpdateSerializer,
)
from .services import (
    calculate_revertible_until,
    create_inventory_items,
    finish_inventory_item,
    get_active_items,
    get_inventory_summary,
    get_user_item,
    move_inventory_item,
    update_inventory_item,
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


# 재고 상세 (GET: 상세 조회 INV-05 / PATCH: 개봉·남은 양·소비기한 수정, INV-05)
@api_view(["GET", "PATCH"])
def inventory_item_detail(request, item_id):
    # 내 재고 한 건 (없거나 다른 사용자의 재고면 404)
    item = get_user_item(request.user, item_id=item_id)

    # 상세 조회
    if request.method == "GET":
        # 응답 (남은 일수 기준 날짜는 목록과 같은 방식으로 context에 담아 넘김)
        serializer = InventoryItemDetailSerializer(item, context={"today": timezone.localdate()})

        return Response(serializer.data)

    # 수정
    elif request.method == "PATCH":
        # 요청 검증 (한 번에 한 종류, 지금 재고 상태와 비교)
        serializer = InventoryItemUpdateSerializer(data=request.data, context={"item": item})
        serializer.is_valid(raise_exception=True)

        # 수정 저장 (행 잠금, active가 아니면 409)
        update_inventory_item(
            item_id,
            serializer.validated_data["field"],
            serializer.validated_data["value"],
        )

        # 바뀐 재고를 다시 읽어 상세 형식 + score로 응답
        updated = get_user_item(request.user, item_id=item_id)
        data = InventoryItemDetailSerializer(updated, context={"today": timezone.localdate()}).data

        return Response({**data, "score": None})  # 남은 양·소비기한 수정에는 점수 없음 (명세)


# 보관 위치 이동 (INV-05, P0는 통째로만 / 소분은 INV-09)
@api_view(["POST"])
def inventory_item_move(request, item_id):
    # 내 재고 (없거나 다른 사용자의 재고면 404)
    item = get_user_item(request.user, item_id=item_id)

    # 요청 검증 (지금 재고 상태와 비교하므로 context로 재고를 넘김)
    serializer = InventoryItemMoveSerializer(data=request.data, context={"item": item})
    serializer.is_valid(raise_exception=True)

    # 이동 저장 (행 잠금, active가 아니면 409)
    thawed = move_inventory_item(item_id, serializer.validated_data["storage"])

    # 바뀐 재고를 다시 읽어 상세 형식으로 응답 (새 이벤트 포함)
    moved = get_user_item(
        request.user,
        item_id=item_id,
    )

    return Response(
        {
            "item": InventoryItemDetailSerializer(
                moved, context={"today": timezone.localdate()}
            ).data,
            "new_item": None,  # 소분(INV-09, P1)에서 새로 만든 재고
            "thawed": thawed,
        }
    )


# 다 씀·버림 응답 문구의 동작 이름
FINISH_LABEL = {
    InventoryEvent.EventType.USED_UP: "다 씀",
    InventoryEvent.EventType.DISCARDED: "폐기",
}


# 다 씀·버림 공통 흐름 (INV-06)
def finish_response(request, item_id, event_type):
    # 내 재고 (없거나 다른 사용자의 재고면 404)
    item = get_user_item(request.user, item_id=item_id)

    # 처리 (행 잠금, active가 아니면 409, 점수까지 한 트랜잭션)
    event, score = finish_inventory_item(item_id, event_type)

    # 결과 문구: 금액이 있으면 "1,800원어치 폐기", 없으면 "두부 폐기"
    label = FINISH_LABEL[event_type]
    if event.value_delta is not None:
        message = f"{event.value_delta:,}원어치 {label}"
    else:
        message = f"{item.ingredient.ingredient_name} {label}"

    return Response(
        {
            "item_id": item_id,
            "status": event.item.status,
            "event_id": event.event_id,
            "value_delta": event.value_delta,
            "message": message,
            "score": score,
            "revertible_until": calculate_revertible_until(event.created_at).isoformat(),
        }
    )


# 다 씀 (INV-06)
@api_view(["POST"])
def inventory_item_use_up(request, item_id):
    return finish_response(request, item_id, InventoryEvent.EventType.USED_UP)


# 버림 (INV-06)
@api_view(["POST"])
def inventory_item_discard(request, item_id):
    return finish_response(request, item_id, InventoryEvent.EventType.DISCARDED)

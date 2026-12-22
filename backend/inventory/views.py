"""
재고 API입니다.
요청 검증은 serializers, 저장·계산은 services에 맡기고, 여기서는 흐름만 연결합니다.
"""

from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import (
    CreatedInventoryItemSerializer,
    GroupActionSerializer,
    GroupFrozenSerializer,
    InventoryItemBulkCreateSerializer,
    InventoryItemSerializer,
    RecentlyUsedGroupSerializer,
    RevertEventsSerializer,
)
from .services import (
    calculate_chip_revertible_until,
    create_inventory_items,
    get_active_items,
    get_recently_used_groups,
    get_sharing_item_ids,
    get_use_first_group_ids,
    revert_events,
    set_group_frozen,
    turn_off_group,
    use_oldest_item,
)


# 재고 목록 (GET: 내 재료 INV-04 / POST: 재료 직접 추가 INV-03)
@api_view(["GET", "POST"])
def inventory_item_list(request):
    # 내 재료 조회
    if request.method == "GET":
        items = list(get_active_items(request.user))

        # 먼저 쓸 재료는 한 번만 계산해서 모든 건이 같은 결과를 씀 (추천·점수와 같은 함수)
        context = {
            "use_first_group_ids": get_use_first_group_ids(request.user),
            "sharing_item_ids": get_sharing_item_ids(request.user),
        }

        response_data = {
            "summary": {"total_count": len(items)},
            "results": InventoryItemSerializer(items, many=True, context=context).data,
            "recently_used": RecentlyUsedGroupSerializer(
                get_recently_used_groups(request.user), many=True
            ).data,
        }

        return Response(response_data)

    # 재료 직접 추가 (group_id로 추가하면 빈 칩 다시 추가)
    elif request.method == "POST":
        # 입력 검증 (오류면 400, fields에 items.1.purchase_date 형식)
        serializer = InventoryItemBulkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # 저장 (하나의 트랜잭션, 로그인한 사용자의 재고로)
        items = create_inventory_items(request.user, serializer.validated_data["items"])

        return Response(
            {
                "created_items": CreatedInventoryItemSerializer(items, many=True).data,
                "revertible_until": calculate_chip_revertible_until(timezone.now()),
            },
            status=status.HTTP_201_CREATED,
        )


# 칩 끄기 (INV-06: 그 그룹의 active 건 전부 없음 처리, 점수 없음)
@api_view(["POST"])
def inventory_item_turn_off(request):
    serializer = GroupActionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    group = serializer.validated_data["group"]

    results = turn_off_group(request.user, group)

    return Response(
        {
            "group_id": group.group_id,
            "turned_off": [
                {"item_id": item.item_id, "event_id": event.event_id} for item, event in results
            ],
            "message": f"{group.group_name} 없음 처리",
            "score": None,
            "revertible_until": calculate_chip_revertible_until(timezone.now()),
        }
    )


# 1건 다 씀 (INV-06: 그 그룹의 가장 오래된 건, 점수 없음)
@api_view(["POST"])
def inventory_item_use_oldest(request):
    serializer = GroupActionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    group = serializer.validated_data["group"]

    item, event, remaining = use_oldest_item(request.user, group)

    return Response(
        {
            "group_id": group.group_id,
            "item_id": item.item_id,
            "event_id": event.event_id,
            "status": item.status,
            "remaining_lot_cnt": remaining,
            "message": f"{group.group_name} 1건 다 씀",
            "score": None,
            "revertible_until": calculate_chip_revertible_until(timezone.now()),
        }
    )


# 얼림 표시·해제 (INV-06: 그 그룹의 active 건 전부, 이벤트·점수 없음)
@api_view(["POST"])
def inventory_item_set_frozen(request):
    serializer = GroupFrozenSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    group = serializer.validated_data["group"]
    is_frozen = serializer.validated_data["is_frozen"]

    lot_cnt = set_group_frozen(request.user, group, is_frozen)

    return Response({"group_id": group.group_id, "is_frozen": is_frozen, "lot_cnt": lot_cnt})


# 칩 처리 되돌리기 (INV-06: 이벤트 여러 개를 한 번에, 하나라도 안 되면 전부 실패)
@api_view(["POST"])
def inventory_event_revert(request):
    serializer = RevertEventsSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    results = revert_events(request.user, serializer.validated_data["event_ids"])

    return Response(
        {
            "reverted": [
                {
                    "event_id": event.event_id,
                    "reverted_event_id": reverted.event_id,
                    "item_id": item.item_id,
                    "item_status": item.status,
                }
                for event, reverted, item in results
            ],
            "score": None,
        }
    )

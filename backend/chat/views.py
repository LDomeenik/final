"""
나눔 글 1:1 채팅 API입니다. (COM-10)
조회·저장은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from common.pagination import ApiCursorPagination

from .models import ChatMessage
from .serializers import (
    MessageCreateSerializer,
    MessageQuerySerializer,
    MessageSerializer,
    MessageUpdateSerializer,
    ReadSerializer,
    ReportSerializer,
    partner_summary,
    post_summary,
)
from .services import (
    block_partner,
    delete_message,
    delete_room,
    get_block_status,
    get_closed_reason,
    get_messages,
    get_my_room,
    get_partner,
    get_partner_last_read_id,
    get_room_list,
    mark_room_read,
    open_room,
    report_partner,
    send_message,
    unblock_partner,
    update_message,
)


# 최근에 대화한 순 20개씩
class ChatRoomPagination(ApiCursorPagination):
    page_size = 20
    # 메시지 번호는 보낸 순서라 시각이 같아도 순서가 정해짐
    ordering = ("-last_message_id",)


# 채팅방 정보 응답 모양
def room_info(request, room):
    is_blocked_by_me, _ = get_block_status(request.user, get_partner(request.user, room))
    return {
        "room_id": room.room_id,
        "partner": partner_summary(request, room),
        "post": post_summary(request, room),
        "partner_last_read_id": get_partner_last_read_id(request.user, room),
        "is_blocked_by_me": is_blocked_by_me,
        "closed_reason": get_closed_reason(request.user, room) or None,
    }


# 채팅 시작 (POST /posts/{post_id}/chat/, 이미 있으면 그 방을 200으로)
@api_view(["POST"])
def chat_open(request, post_id):
    room, is_created = open_room(request.user, post_id)
    status_code = status.HTTP_201_CREATED if is_created else status.HTTP_200_OK
    return Response(room_info(request, room), status=status_code)


# 내 채팅 목록 (GET /chats/)
@api_view(["GET"])
def chat_list(request):
    paginator = ChatRoomPagination()
    page = paginator.paginate_queryset(get_room_list(request.user), request)

    # 방마다 조회하지 않고 마지막 메시지를 한 번에 가져옴
    last_ids = []
    for room in page:
        last_ids.append(room.last_message_id)
    last_messages = ChatMessage.objects.in_bulk(last_ids)

    rows = []
    for room in page:
        message = last_messages[room.last_message_id]
        rows.append(
            {
                "room_id": room.room_id,
                "partner": partner_summary(request, room),
                "post": post_summary(request, room),
                "last_message": MessageSerializer(message, context={"request": request}).data,
                "unread_cnt": room.unread_cnt,
            }
        )
    return paginator.get_paginated_response(rows)


# 채팅방 삭제 (DELETE /chats/{room_id}/, 내 목록에서만)
@api_view(["DELETE"])
def chat_detail(request, room_id):
    delete_room(request.user, get_my_room(request.user, room_id))
    return Response(status=status.HTTP_204_NO_CONTENT)


# 메시지 목록 (GET, 화면이 3초마다 부름) · 보내기 (POST), /chats/{room_id}/messages/
@api_view(["GET", "POST"])
def message_list(request, room_id):
    context = {"request": request}
    room = get_my_room(request.user, room_id)

    if request.method == "GET":
        query = MessageQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        messages, has_more = get_messages(request.user, room, query.validated_data.get("before"))
        return Response(
            {
                "room": room_info(request, room),
                "results": MessageSerializer(messages, many=True, context=context).data,
                "has_more": has_more,
            }
        )

    serializer = MessageCreateSerializer(data=request.data, context=context)
    serializer.is_valid(raise_exception=True)
    message = send_message(request.user, room, **serializer.validated_data)
    return Response(
        MessageSerializer(message, context=context).data, status=status.HTTP_201_CREATED
    )


# 메시지 수정 (PATCH) · 삭제 (DELETE), /chat-messages/{message_id}/
@api_view(["PATCH", "DELETE"])
def message_detail(request, message_id):
    if request.method == "DELETE":
        delete_message(request.user, message_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = MessageUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    message = update_message(request.user, message_id, serializer.validated_data["content"])
    return Response(MessageSerializer(message, context={"request": request}).data)


# 읽음 처리 (POST /chats/{room_id}/read/)
@api_view(["POST"])
def chat_read(request, room_id):
    room = get_my_room(request.user, room_id)
    serializer = ReadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    mark_room_read(request.user, room, serializer.validated_data["message_id"])
    return Response(status=status.HTTP_204_NO_CONTENT)


# 상대 차단 (POST) · 해제 (DELETE), /chats/{room_id}/block/
@api_view(["POST", "DELETE"])
def chat_block(request, room_id):
    room = get_my_room(request.user, room_id)
    if request.method == "POST":
        block_partner(request.user, room)
    else:
        unblock_partner(request.user, room)
    return Response(room_info(request, room))


# 상대·메시지 신고 (POST /chats/{room_id}/report/)
@api_view(["POST"])
def chat_report(request, room_id):
    room = get_my_room(request.user, room_id)
    serializer = ReportSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    report_partner(request.user, room, **serializer.validated_data)
    return Response(status=status.HTTP_204_NO_CONTENT)

"""
나눔 글 1:1 채팅(COM-10) 로직입니다.
새 메시지는 웹소켓 대신 화면이 몇 초마다 메시지 목록을 다시 불러와 확인합니다.
"""

from functools import partial

from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Case, Count, F, Max, Q, When
from django.db.models.functions import Greatest
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound, PermissionDenied

from common.exceptions import ConflictError
from community.models import Post, ShareDetail
from community.services import get_visible_post
from notifications.models import Notification
from notifications.services import create_notification, mark_as_read

from .models import ChatBlock, ChatMessage, ChatReport, ChatRoom

# 한 번에 불러오는 메시지 수
MESSAGE_PAGE_SIZE = 30


# 내가 참여한 채팅방 (글 작성자이거나 채팅을 건 사람)
def get_rooms(user):
    return ChatRoom.objects.filter(Q(guest=user) | Q(post__author=user)).select_related(
        "guest", "post__author", "post__share_detail"
    )


# 채팅방 하나 (참여하지 않은 방은 있는지도 알려 주지 않도록 404)
def get_my_room(user, room_id):
    return get_object_or_404(get_rooms(user), room_id=room_id)


# 채팅 상대
def get_partner(user, room):
    if room.guest_id == user.id:
        return room.post.author
    return room.guest


# 상대가 마지막으로 읽은 메시지 번호
def get_partner_last_read_id(user, room):
    if room.guest_id == user.id:
        return room.author_last_read_id
    return room.guest_last_read_id


# 내가 채팅방을 삭제할 때의 마지막 메시지 번호 (이 번호까지는 나에게 보이지 않음)
def get_my_cleared_id(user, room):
    if room.guest_id == user.id:
        return room.guest_cleared_id
    return room.author_cleared_id


# 내 채팅 목록 (보여 줄 메시지가 있는 방만, 정렬은 ChatRoomPagination)
def get_room_list(user):
    """
    - 방마다 붙이는 값: last_message_id (마지막 메시지 번호), unread_cnt (안 읽은 상대 메시지 수)
    """

    rooms = get_rooms(user).filter(last_message_at__isnull=False)
    rooms = rooms.annotate(
        my_last_read_id=Case(
            When(guest=user, then=F("guest_last_read_id")), default=F("author_last_read_id")
        ),
        my_cleared_id=Case(
            When(guest=user, then=F("guest_cleared_id")), default=F("author_cleared_id")
        ),
    )
    unread = (
        Q(messages__message_id__gt=Greatest(F("my_last_read_id"), F("my_cleared_id")))
        & Q(messages__is_deleted=False)
        & ~Q(messages__sender=user)
    )
    rooms = rooms.annotate(
        last_message_id=Max("messages__message_id"),
        unread_cnt=Count("messages", filter=unread),
    )
    # 내가 삭제한 방은 그 뒤에 새 메시지가 왔을 때만
    return rooms.filter(last_message_id__gt=F("my_cleared_id")).prefetch_related("post__images")


# 두 사람의 차단 상태: (내가 차단함, 상대가 나를 차단함)
def get_block_status(user, partner):
    is_blocked_by_me = ChatBlock.objects.filter(blocker=user, blocked=partner).exists()
    is_blocked_by_partner = ChatBlock.objects.filter(blocker=partner, blocked=user).exists()
    return is_blocked_by_me, is_blocked_by_partner


# 메시지를 보낼 수 없는 이유 (보낼 수 있으면 빈 글자)
def get_closed_reason(user, room):
    """
    상대가 나를 차단했을 때는 차단 사실을 드러내지 않는 문구를 씁니다.
    """

    partner = get_partner(user, room)
    if not partner.is_active:
        return "탈퇴한 사용자와는 더 대화할 수 없어요."
    if room.post.is_deleted:
        return "글이 삭제돼서 더 대화할 수 없어요."

    is_blocked_by_me, is_blocked_by_partner = get_block_status(user, partner)
    if is_blocked_by_me:
        return "차단한 상대예요. 차단을 풀면 다시 대화할 수 있어요."
    if is_blocked_by_partner:
        return "지금은 이 상대에게 메시지를 보낼 수 없어요."
    return ""


def check_open(user, room):
    reason = get_closed_reason(user, room)
    if reason:
        raise ConflictError(reason)


# 채팅 시작 (POST /posts/{post_id}/chat/)
def open_room(user, post_id):
    """
    - 이미 있는 채팅방이면 그 방을 돌려줌 (거래가 끝난 뒤에도)
    - 거래가 끝난 글이나 차단한 사이에서는 새로 시작할 수 없음 (409)
    - 반환: (채팅방, 새로 만들었는지)
    """

    post = get_visible_post(user, post_id)
    if post.board != Post.Board.SHARE:
        raise NotFound()
    if post.author == user:
        raise ConflictError("내 글에는 채팅을 걸 수 없어요.")

    room = get_rooms(user).filter(post=post, guest=user).first()
    if room is not None:
        return room, False

    if post.share_detail.trade_status == ShareDetail.TradeStatus.DONE:
        raise ConflictError("거래가 끝난 글이라 채팅을 시작할 수 없어요.")
    check_open(user, ChatRoom(post=post, guest=user))

    # 버튼을 동시에 두 번 눌러도 방은 하나 (uq_chat_room_guest)
    room, is_created = ChatRoom.objects.get_or_create(post=post, guest=user)
    return get_my_room(user, room.room_id), is_created


# 메시지 한 묶음 (GET /chats/{room_id}/messages/)
def get_messages(user, room, before=None):
    """
    - before: 이 번호보다 앞의 메시지 (없으면 가장 최근 메시지)
    - 반환: (오래된 순 메시지 최대 30개, 그 앞에 더 있는지)
    """

    messages = room.messages.filter(message_id__gt=get_my_cleared_id(user, room))
    messages = messages.order_by("-message_id")
    if before is not None:
        messages = messages.filter(message_id__lt=before)
    page = list(messages[: MESSAGE_PAGE_SIZE + 1])
    has_more = len(page) > MESSAGE_PAGE_SIZE
    page = page[:MESSAGE_PAGE_SIZE]
    page.reverse()
    return page, has_more


# 채팅방 잠금 (보내기와 차단이 서로 엇갈리지 않게, 호출한 쪽의 트랜잭션이 끝날 때까지)
def lock_room(room):
    ChatRoom.objects.select_for_update().get(pk=room.pk)


# 메시지 보내기 (POST /chats/{room_id}/messages/)
@transaction.atomic
def send_message(user, room, content, image_path):
    """
    방을 잠그고 저장하므로 한 방의 메시지 번호는 보이는 순서와 같습니다.
    (번호로 읽음 위치를 기억하기 때문에 순서가 뒤바뀌면 안 읽은 메시지가 읽음이 됨)
    """

    lock_room(room)
    check_open(user, room)
    message = ChatMessage.objects.create(
        room=room, sender=user, content=content, image_path=image_path
    )
    ChatRoom.objects.filter(pk=room.pk).update(last_message_at=message.created_at)
    notify_message(message, get_partner(user, room))
    return message


# 이 방의 안 읽은 채팅 알림
def get_unread_notifications(user, room):
    return Notification.objects.filter(
        recipient=user,
        notif_type=Notification.NotifType.CHAT_MESSAGE,
        target_id=room.room_id,
        is_read=False,
    )


# 새 메시지 알림 (방마다 안 읽은 알림은 하나만, 메시지 내용은 넣지 않음)
def notify_message(message, partner):
    room = message.room
    if get_unread_notifications(partner, room).exists():
        return
    create_notification(
        partner,
        Notification.NotifType.CHAT_MESSAGE,
        f"{message.sender.nickname}님이 '{room.post.share_detail.title}' 글로 메시지를 보냈어요",
        actor=message.sender,
        target_type="chat_room",
        target_id=room.room_id,
        extra_key=message.message_id,
    )


# 읽음 처리 (POST /chats/{room_id}/read/)
def mark_room_read(user, room, message_id):
    """
    - message_id: 화면에 보인 마지막 메시지 번호 (이 방의 메시지가 아니면 404)
    늦게 도착한 요청이 읽은 위치를 뒤로 돌리지 않도록 더 큰 번호만 저장합니다.
    """

    get_object_or_404(room.messages, message_id=message_id)
    field = "guest_last_read_id" if room.guest_id == user.id else "author_last_read_id"
    ChatRoom.objects.filter(pk=room.pk).update(**{field: Greatest(F(field), message_id)})
    mark_as_read(get_unread_notifications(user, room))


# 채팅방 삭제 (DELETE /chats/{room_id}/, 내 화면에서만 사라지고 상대의 대화는 그대로)
@transaction.atomic
def delete_room(user, room):
    """
    지운 뒤 상대가 메시지를 보내면 새 메시지부터 다시 보입니다.
    """

    lock_room(room)
    last_message = room.messages.last()
    if last_message is not None:
        side = "guest" if room.guest_id == user.id else "author"
        ChatRoom.objects.filter(pk=room.pk).update(**{f"{side}_cleared_id": last_message.pk})
    mark_as_read(get_unread_notifications(user, room))


# 내 메시지 하나 (수정·삭제용, 호출한 쪽의 트랜잭션이 끝날 때까지 잠금)
def lock_my_message(user, message_id):
    """
    - 없는 메시지·삭제된 메시지·내가 없는 방의 메시지는 404, 상대가 보낸 메시지는 403
    """

    message = get_object_or_404(
        ChatMessage.objects.select_for_update(),
        message_id=message_id,
        room__in=get_rooms(user).values("room_id"),
    )
    if message.is_deleted:
        raise NotFound("삭제된 메시지예요")
    if message.sender_id != user.id:
        raise PermissionDenied("내가 보낸 메시지만 수정하거나 삭제할 수 있어요.")
    return message


# 메시지 수정 (PATCH /chat-messages/{message_id}/, 글만 바꿀 수 있음)
@transaction.atomic
def update_message(user, message_id, content):
    message = lock_my_message(user, message_id)
    check_open(user, get_my_room(user, message.room_id))
    if message.content != content:
        message.content = content
        message.is_edited = True
        message.save(update_fields=["content", "is_edited"])
    return message


# 메시지 삭제 (DELETE /chat-messages/{message_id}/, 차단한 뒤에도 할 수 있음)
@transaction.atomic
def delete_message(user, message_id):
    message = lock_my_message(user, message_id)
    image_path = message.image_path
    message.content = ""
    message.image_path = ""
    message.is_deleted = True
    message.save(update_fields=["content", "image_path", "is_deleted"])

    # 사진 파일도 삭제 (신고된 사진은 관리자가 확인할 수 있게 남김)
    if image_path and not message.reports.exists():
        # 파일은 되돌릴 수 없어서 DB 저장이 확정된 뒤에
        transaction.on_commit(partial(default_storage.delete, image_path), robust=True)


# 차단 (POST) · 해제 (DELETE), /chats/{room_id}/block/ (여러 번 보내도 결과가 같음)
@transaction.atomic
def block_partner(user, room):
    lock_room(room)
    ChatBlock.objects.get_or_create(blocker=user, blocked=get_partner(user, room))


def unblock_partner(user, room):
    ChatBlock.objects.filter(blocker=user, blocked=get_partner(user, room)).delete()


# 신고 (POST /chats/{room_id}/report/)
@transaction.atomic
def report_partner(user, room, reason, detail="", message_id=None):
    """
    - message_id: 신고할 메시지 (상대가 보낸 것만, 없으면 상대 전체를 신고)
    - 같은 대상을 이미 신고했으면 409
    """

    message = None
    values = {"reported": get_partner(user, room), "reason": reason, "detail": detail}
    if message_id is not None:
        # 신고 내용을 복사하는 동안 상대가 고치거나 지우지 못하게 잠금
        message = get_object_or_404(
            room.messages.select_for_update().exclude(sender=user),
            message_id=message_id,
            is_deleted=False,
        )
        values["message_content"] = message.content
        values["message_image_path"] = message.image_path

    _, is_created = ChatReport.objects.get_or_create(
        reporter=user, room=room, message=message, defaults=values
    )
    if not is_created:
        raise ConflictError("이미 신고했어요. 확인할 때까지 기다려 주세요.")

"""
알림 만들기(NOTI-01)와 조회·읽음 처리·삭제(NOTI-02) 로직입니다.
다른 앱은 create_notification을 불러서 알림을 만듭니다.
"""

from datetime import timedelta

from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Notification

# 목록과 안 읽은 개수에 보여 줄 기간
VISIBLE_PERIOD = timedelta(days=30)


# 같은 알림인지 구분하는 키
def make_dedup_key(recipient, notif_type, actor, target_id, extra_key):
    actor_id = actor.id if actor else ""
    return f"{notif_type}:{actor_id}:{recipient.id}:{target_id}:{extra_key}"


# 알림 만들기 (알림의 원인이 된 저장과 같은 트랜잭션에서 부름)
def create_notification(
    recipient, notif_type, message, *, actor=None, target_type=None, target_id=None, extra_key=""
):
    """
    - recipient: 받는 사용자 (탈퇴했거나 행동한 본인이면 만들지 않음)
    - notif_type: Notification.NotifType
    - actor: 행동한 사용자 (뱃지 같은 시스템 알림은 None)
    - target_type, target_id: 눌렀을 때 이동할 대상
    - extra_key: 같은 사람·대상·종류여도 따로 알려야 할 때 구분할 값 (댓글 번호, 거래 상태 등)

    같은 알림이 이미 있으면 새로 만들지 않습니다. (좋아요를 껐다 켜도 한 번만)
    """

    if recipient == actor or not recipient.is_active:
        return

    key = make_dedup_key(recipient, notif_type, actor, target_id, extra_key)
    notification = Notification(
        recipient=recipient,
        notif_type=notif_type,
        actor=actor,
        target_type=target_type,
        target_id=target_id,
        message=message[:200],
        dedup_key=key,
    )
    # 동시에 같은 알림이 생겨도 오류 없이 하나만 저장 (dedup_key 유니크)
    Notification.objects.bulk_create([notification], ignore_conflicts=True)


# 알림 없던 일로 하기 (알린 일이 취소됐을 때, 예: 뱃지 회수)
def withdraw_notification(recipient, notif_type, *, actor=None, target_id=None, extra_key=""):
    """
    사용자가 지우는 것(hide_notifications)과 달리 행까지 지웁니다.
    행이 남아 있으면 같은 일이 다시 생겼을 때 중복으로 보고 알림을 만들지 않기 때문입니다.
    """

    key = make_dedup_key(recipient, notif_type, actor, target_id, extra_key)
    Notification.objects.filter(dedup_key=key).delete()


# 내 알림 (최근 30일, 지운 알림 제외)
def get_notifications(user):
    return Notification.objects.filter(
        recipient=user, is_deleted=False, created_at__gte=timezone.now() - VISIBLE_PERIOD
    )


# 읽음 처리 (이미 읽은 알림의 읽은 시각은 그대로)
def mark_as_read(notifications):
    notifications.filter(is_read=False).update(is_read=True, read_at=timezone.now())


# 알림 지우기 (행은 남기고 숨김)
def hide_notifications(notifications):
    """
    읽음 처리도 함께 합니다. 채팅은 안 읽은 알림이 남아 있으면 새 알림을 만들지 않아서,
    안 읽은 채로 숨기면 그 방의 다음 메시지 알림이 오지 않습니다.
    """

    now = timezone.now()
    notifications.update(is_deleted=True, is_read=True, read_at=Coalesce("read_at", now))

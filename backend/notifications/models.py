from django.conf import settings
from django.db import models


# 알림
class Notification(models.Model):
    """
    사용자에게 보여 줄 알림과, 눌렀을 때 이동할 대상을 저장합니다.
    사용자가 지운 알림은 is_deleted로 숨깁니다. (행을 지우면 dedup_key도 사라져 같은 알림이 다시 옴)
    탈퇴한 사용자가 보낸 알림만 탈퇴할 때 행을 지웁니다.

    - notification_id: 알림 식별자
    - recipient: 받는 사용자 (DB 컬럼명: recipient_id)
    - notif_type: 알림 종류
    - actor: 행동한 사용자 (시스템 알림은 NULL, DB 컬럼명: actor_id)
    - target_type: 이동 대상 (post: 게시글 / user: 프로필 / follow_request: 받은 요청 목록
      / chat_room: 채팅방 / recipe: 레시피)
    - target_id: 이동 대상 번호
    - message: 표시 문구
    - dedup_key: 중복 방지 키 (같은 알림은 한 번만, services.create_notification에서 만듦)
    - is_read: 읽음 여부 (기본값: False)
    - read_at: 읽은 시각
    - is_deleted: 받은 사용자가 지웠는지 여부 (기본값: False)
    - created_at: 생성 시각
    """

    # 알림 종류
    class NotifType(models.TextChoices):
        COMMENT = "comment", "댓글"
        REPLY = "reply", "답글"
        REACTION = "reaction", "좋아요·관심"
        FOLLOW = "follow", "새 팔로워"
        FOLLOW_REQUEST = "follow_request", "팔로우 요청"
        FOLLOW_ACCEPTED = "follow_accepted", "팔로우 승인"
        TRADE_STATUS = "trade_status", "거래 상태 변경"
        BADGE_EARNED = "badge_earned", "뱃지 획득"
        CHAT_MESSAGE = "chat_message", "채팅 메시지"
        RECIPE_SHARED = "recipe_shared", "레시피 공유"

    # 필드 정의
    notification_id = models.BigAutoField(primary_key=True)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    notif_type = models.CharField(max_length=20, choices=NotifType.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    target_type = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    target_id = models.BigIntegerField(null=True, blank=True)
    message = models.CharField(max_length=200)
    dedup_key = models.CharField(max_length=100, null=True, blank=True, unique=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "notification"
        ordering = ["-created_at", "-notification_id"]
        indexes = [
            # 안 읽은 개수·목록용
            models.Index(
                fields=["recipient", "is_read", "created_at"], name="idx_notification_recipient"
            ),
        ]

    def __str__(self):
        return f"{self.recipient_id} · {self.message[:20]}"

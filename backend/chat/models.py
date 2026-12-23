from django.conf import settings
from django.db import models

from community.models import Post


# 채팅방 (나눔 글 하나 × 채팅을 건 사람 한 명)
class ChatRoom(models.Model):
    """
    나눔 글 작성자와 채팅을 건 사람의 1:1 대화를 저장합니다.
    작성자는 post.author라서 따로 저장하지 않습니다.

    - room_id: 채팅방 식별자
    - post: 나눔 글 (DB 컬럼명: post_id)
    - guest: 채팅을 건 사람 (DB 컬럼명: guest_id)
    - author_last_read_id: 글 작성자가 마지막으로 읽은 메시지 번호 (없으면 0)
    - guest_last_read_id: 채팅을 건 사람이 마지막으로 읽은 메시지 번호 (없으면 0)
    - author_cleared_id: 글 작성자가 채팅방을 삭제할 때의 마지막 메시지 번호 (안 지웠으면 0)
    - guest_cleared_id: 채팅을 건 사람이 채팅방을 삭제할 때의 마지막 메시지 번호 (안 지웠으면 0)
      삭제한 사람에게는 이 번호까지의 메시지를 보여 주지 않음
    - last_message_at: 마지막 메시지 시각 (아직 메시지가 없으면 NULL, 목록에 나오지 않음)
    - created_at: 생성 시각
    """

    # 필드 정의
    room_id = models.BigAutoField(primary_key=True)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="chat_rooms")
    guest = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_rooms"
    )
    author_last_read_id = models.BigIntegerField(default=0)
    guest_last_read_id = models.BigIntegerField(default=0)
    author_cleared_id = models.BigIntegerField(default=0)
    guest_cleared_id = models.BigIntegerField(default=0)
    last_message_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "chat_room"
        ordering = ["-last_message_at", "-room_id"]
        constraints = [
            # 글 하나에 한 사람당 채팅방 하나
            models.UniqueConstraint(fields=["post", "guest"], name="uq_chat_room_guest"),
        ]

    def __str__(self):
        return f"{self.room_id} · 글 {self.post_id}"


# 채팅 메시지
class ChatMessage(models.Model):
    """
    채팅방의 메시지를 저장합니다. 글과 사진 중 하나 이상이 있습니다. (보내기 API에서 확인)
    삭제하면 자리만 남기고 내용과 사진 경로를 비웁니다. (개인적인 대화라 원문을 보관하지 않음)

    - message_id: 메시지 식별자
    - room: 채팅방 (DB 컬럼명: room_id)
    - sender: 보낸 사람 (DB 컬럼명: sender_id)
    - content: 내용 (500자 이하, 사진만 보내면 빈 글자)
    - image_path: 사진 경로 (없으면 빈 글자)
    - is_edited: 수정 여부 (기본값: False)
    - is_deleted: 삭제 여부 (기본값: False)
    - created_at: 보낸 시각
    """

    # 필드 정의
    message_id = models.BigAutoField(primary_key=True)
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="chat_messages"
    )
    content = models.CharField(max_length=500, blank=True)
    image_path = models.CharField(max_length=300, blank=True)
    is_edited = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "chat_message"
        ordering = ["message_id"]
        indexes = [
            # 채팅방별 최근 메시지용
            models.Index(fields=["room", "message_id"], name="idx_chat_message_room"),
        ]

    def __str__(self):
        return f"{self.message_id} · 채팅방 {self.room_id}"


# 채팅 차단
class ChatBlock(models.Model):
    """
    한 사용자가 다른 사용자를 채팅에서 차단한 상태를 저장합니다. 해제하면 행을 지웁니다.
    어느 한쪽이라도 차단하면 두 사람은 모든 나눔 글에서 메시지를 주고받을 수 없습니다.

    - block_id: 차단 식별자
    - blocker: 차단한 사용자 (DB 컬럼명: blocker_id)
    - blocked: 차단당한 사용자 (DB 컬럼명: blocked_id)
    - created_at: 차단 시각
    """

    # 필드 정의
    block_id = models.BigAutoField(primary_key=True)
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_blocks"
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "chat_block"
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="uq_chat_block_pair"),
        ]

    def __str__(self):
        return f"{self.blocker_id} → {self.blocked_id}"


# 채팅 신고
class ChatReport(models.Model):
    """
    채팅 상대나 메시지에 대한 신고를 저장합니다. 관리자가 Admin에서 확인합니다.
    나중에 메시지를 고치거나 지워도 확인할 수 있게 신고할 때의 내용을 복사해 둡니다.

    - report_id: 신고 식별자
    - reporter: 신고한 사용자 (DB 컬럼명: reporter_id)
    - reported: 신고당한 사용자 (DB 컬럼명: reported_id)
    - room: 채팅방 (DB 컬럼명: room_id)
    - message: 신고한 메시지 (상대 전체를 신고하면 NULL, DB 컬럼명: message_id)
    - reason: 신고 이유
    - detail: 자세한 내용 (선택, 500자 이하)
    - message_content: 신고할 때의 메시지 내용
    - message_image_path: 신고할 때의 사진 경로
    - is_handled: 관리자 처리 여부 (기본값: False)
    - created_at: 신고 시각
    """

    # 신고 이유
    class Reason(models.TextChoices):
        ABUSE = "abuse", "욕설·비방"
        FRAUD = "fraud", "사기·약속 불이행"
        SEXUAL = "sexual", "성적인 내용"
        SPAM = "spam", "광고·도배"
        ETC = "etc", "기타"

    # 필드 정의
    report_id = models.BigAutoField(primary_key=True)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_reports"
    )
    reported = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name="reports")
    message = models.ForeignKey(
        ChatMessage, on_delete=models.CASCADE, null=True, blank=True, related_name="reports"
    )
    reason = models.CharField(max_length=10, choices=Reason.choices)
    detail = models.CharField(max_length=500, blank=True)
    message_content = models.CharField(max_length=500, blank=True)
    message_image_path = models.CharField(max_length=300, blank=True)
    is_handled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "chat_report"
        ordering = ["-created_at", "-report_id"]
        constraints = [
            # 같은 메시지(또는 같은 상대)는 한 번만 신고 (message가 NULL이어도 같은 값으로 봄)
            models.UniqueConstraint(
                fields=["reporter", "room", "message"],
                name="uq_chat_report_target",
                nulls_distinct=False,
            ),
        ]

    def __str__(self):
        return f"{self.report_id} · {self.get_reason_display()}"

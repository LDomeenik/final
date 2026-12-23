"""
채팅 관리자 화면입니다.
개인적인 대화라서 채팅방과 메시지는 등록하지 않고, 신고된 내용만 확인합니다.
"""

from django.contrib import admin

from .models import ChatReport


# 신고 확인 화면 (처리했으면 is_handled만 바꿈)
@admin.register(ChatReport)
class ChatReportAdmin(admin.ModelAdmin):
    list_display = (
        "report_id",
        "reason",
        "reported",
        "reporter",
        "message_content",
        "is_handled",
        "created_at",
    )
    list_filter = ("is_handled", "reason")
    list_select_related = ("reported", "reporter")
    readonly_fields = (
        "reporter",
        "reported",
        "room",
        "message",
        "reason",
        "detail",
        "message_content",
        "message_image_path",
        "created_at",
    )

    # 신고는 화면에서만 접수
    def has_add_permission(self, request):
        return False

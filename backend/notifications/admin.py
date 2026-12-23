from django.contrib import admin

from .models import Notification


# 알림 조회 화면
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "notification_id",
        "recipient",
        "notif_type",
        "message",
        "is_read",
        "is_deleted",
        "created_at",
    )
    list_filter = ("notif_type", "is_read", "is_deleted")
    list_select_related = ("recipient",)
    raw_id_fields = ("recipient", "actor")

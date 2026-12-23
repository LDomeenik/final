from django.contrib import admin

from .models import ShoppingMemo


# 장보기 메모 조회 화면
@admin.register(ShoppingMemo)
class ShoppingMemoAdmin(admin.ModelAdmin):
    list_display = ("memo_id", "user", "name", "group", "is_done", "created_at")
    list_filter = ("is_done",)
    list_select_related = ("user", "group")
    raw_id_fields = ("user", "group")

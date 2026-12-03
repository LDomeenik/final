"""
재고 데이터 관리자 화면입니다.
재고를 조회·수정하고, 재고별 변경 이력은 읽기 전용으로 확인합니다.
"""

from django.contrib import admin

from .models import InventoryEvent, InventoryItem


# 재고 화면 안에서 보여줄 변경 이력 (읽기 전용)
class InventoryEventInline(admin.TabularInline):
    """
    재고 상세 화면 아래에 변경 이력을 시간순으로 보여줍니다.
    이벤트는 수정·삭제하지 않으므로 추가·수정·삭제를 막습니다.
    """

    model = InventoryEvent
    fk_name = "item"  # InventoryItem을 가리키는 FK가 둘(item, related_item)이라 지정
    extra = 0
    can_delete = False
    fields = ("event_type", "quantity_delta", "value_delta", "days_left", "created_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


# 재고 관리 화면
@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    """
    사용자별 재고를 상태·보관 위치로 필터하고 소비기한 순으로 조회합니다.
    """

    # 목록 화면 설정
    list_display = (
        "item_id",
        "user",
        "ingredient",
        "remaining_quantity",
        "unit",
        "storage",
        "expected_expiry_date",
        "status",
    )
    list_filter = ("status", "storage", "expiry_source")
    search_fields = ("ingredient__ingredient_name", "user__email", "user__nickname")
    list_select_related = ("user", "ingredient")
    autocomplete_fields = ("ingredient",)
    raw_id_fields = ("user", "capture_item", "parent_item")  # 목록이 길어질 항목은 ID로 입력
    inlines = (InventoryEventInline,)


# 재고 변경 이력 관리 화면 (읽기 전용)
@admin.register(InventoryEvent)
class InventoryEventAdmin(admin.ModelAdmin):
    """
    재고 변경 이력을 유형별로 조회합니다. 이벤트는 수정·삭제하지 않습니다.
    """

    # 목록 화면 설정
    list_display = (
        "event_id",
        "item",
        "event_type",
        "quantity_delta",
        "value_delta",
        "days_left",
        "created_at",
    )
    list_filter = ("event_type",)
    list_select_related = ("item", "item__ingredient")

    # 읽기 전용 설정
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

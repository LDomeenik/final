"""
입력 데이터 관리자 화면입니다.
캡처와 인식 품목을 조회하며, 인식 원본과 사용자 확정값을 나란히 확인합니다.
"""

from django.contrib import admin

from .models import Capture, CaptureItem


# 캡처 화면 안에서 보여줄 인식 품목 목록
class CaptureItemInline(admin.TabularInline):
    """
    캡처 상세 화면 아래에 인식 품목을 표로 보여줍니다.
    """

    model = CaptureItem
    extra = 0  # 빈 입력 줄을 추가로 띄우지 않음
    fields = (
        "raw_product_name",
        "predicted_ingredient",
        "confirmed_ingredient",
        "confirmed_quantity",
        "confirmed_unit",
        "confirmed_price",
        "is_excluded",
    )
    autocomplete_fields = ("predicted_ingredient", "confirmed_ingredient")


# 캡처 관리 화면
@admin.register(Capture)
class CaptureAdmin(admin.ModelAdmin):
    """
    캡처 목록을 처리 상태·구매처별로 조회합니다.
    """

    # 목록 화면 설정
    list_display = ("capture_id", "user", "platform", "purchase_date", "status", "created_at")
    list_filter = ("status", "platform")
    search_fields = ("user__email", "user__nickname")
    list_select_related = ("user",)
    inlines = (CaptureItemInline,)


# 인식 품목 관리 화면
@admin.register(CaptureItem)
class CaptureItemAdmin(admin.ModelAdmin):
    """
    인식 품목을 예측 재료와 확정 재료를 나란히 놓고 조회합니다.
    """

    # 목록 화면 설정
    list_display = (
        "capture_item_id",
        "capture",
        "raw_product_name",
        "predicted_ingredient",
        "confirmed_ingredient",
        "is_excluded",
    )
    list_filter = ("is_excluded",)
    search_fields = ("raw_product_name",)
    list_select_related = (
        "capture",
        "predicted_ingredient",
        "confirmed_ingredient",
    )
    autocomplete_fields = (
        "predicted_ingredient",
        "confirmed_ingredient",
    )

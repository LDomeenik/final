from django.contrib import admin

from .models import Ingredient, IngredientGroup, ProductAlias


# 재료 그룹 관리 화면
@admin.register(IngredientGroup)
class IngredientGroupAdmin(admin.ModelAdmin):
    """
    재료 그룹 목록을 조회·수정합니다.
    """

    # 목록 화면 설정
    list_display = ("group_id", "group_name", "category", "keep_days", "icon", "is_featured")
    list_filter = ("category", "is_featured")
    search_fields = ("group_name",)


# 표준 재료 관리 화면
@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    """
    표준 재료와 보관 방식별 소비기한 일수를 조회·수정합니다.
    (분류는 재료 그룹을 따라가서 필터)
    """

    # 목록 화면 설정
    list_display = (
        "ingredient_id",
        "ingredient_name",
        "group",
        "default_storage",
        "fridge_days",
        "freezer_days",
        "room_days",
        "opened_days",
        "expiry_basis",
        "quantity_mode",
    )
    list_filter = ("group__category", "expiry_basis", "default_storage", "quantity_mode")
    search_fields = ("ingredient_name", "group__group_name")
    list_select_related = ("group",)


# 상품명 매핑 관리 화면
@admin.register(ProductAlias)
class ProductAliasAdmin(admin.ModelAdmin):
    """
    상품명 → 표준 재료 매핑을 출처·확정 횟수와 함께 조회·수정합니다.
    """

    # 목록 화면 설정
    list_display = ("alias_id", "alias_text", "ingredient", "source", "confirmed_count")
    list_filter = ("source",)
    search_fields = ("alias_text", "ingredient__ingredient_name")
    list_select_related = ("ingredient",)

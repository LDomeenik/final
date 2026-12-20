from django.contrib import admin

from .models import Recipe, RecipeIngredient


# 레시피 화면 안에서 재료를 함께 보기
class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 0
    fields = (
        "sort_order",
        "section",
        "raw_text",
        "ingredient_name",
        "amount_text",
        "group",
        "is_seasoning",
        "is_optional",
        "match_source",
    )


# 레시피 관리 화면
@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    """
    공공·사용자 레시피를 조회·수정합니다. (재료는 아래 inline으로 표시)
    """

    # 목록 화면 설정
    list_display = (
        "recipe_id",
        "recipe_name",
        "source",
        "dish_type",
        "cooking_method",
        "is_recommendable",
        "is_active",
    )
    list_filter = ("source", "dish_type", "is_recommendable", "is_active")
    search_fields = ("recipe_name", "source_recipe_id")
    # 명령이 채우는 값이라 수정 화면에서 숨김
    exclude = ("embedding", "embedding_model", "embedding_text_hash")
    inlines = [RecipeIngredientInline]

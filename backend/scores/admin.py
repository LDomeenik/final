"""
점수 데이터 관리자 화면입니다.
규칙과 뱃지 값은 여기서 조정하고, 점수 이벤트·주간 점수·받은 뱃지는 확인만 합니다.
"""

from django.contrib import admin

from .models import Badge, ScoreEvent, ScoreRule, UserBadge, WeeklyScore


# 점수 규칙 (값 조정, ADM-04)
@admin.register(ScoreRule)
class ScoreRuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "points", "params", "is_active", "updated_at")
    list_editable = ("points", "is_active")


# 점수 이벤트 (읽기 전용: 행은 수정·삭제하지 않음)
@admin.register(ScoreEvent)
class ScoreEventAdmin(admin.ModelAdmin):
    list_display = ("user", "effective_date", "rule", "delta", "reason_text", "item")
    list_filter = ("rule", "week_start")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# 주간 점수 (확인용)
@admin.register(WeeklyScore)
class WeeklyScoreAdmin(admin.ModelAdmin):
    list_display = ("user", "week_start", "current_score", "is_finalized", "final_score")
    list_filter = ("week_start", "is_finalized")


# 뱃지 (조건 값·보너스 조정, ADM-04)
@admin.register(Badge)
class BadgeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "category", "badge_type", "params", "bonus_points", "is_active")
    list_editable = ("bonus_points", "is_active")
    list_filter = ("category",)

    # 판정 로직이 코드와 연결되어 있어서 여기서 만들거나 지우지 않음
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# 받은 뱃지 (확인용)
@admin.register(UserBadge)
class UserBadgeAdmin(admin.ModelAdmin):
    list_display = ("user", "badge", "week_start", "earned_at")
    list_filter = ("badge", "week_start")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

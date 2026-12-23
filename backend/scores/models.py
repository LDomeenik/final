"""
점수 데이터 모델입니다.
점수 규칙(값은 Admin에서 조정), 점수 변화 기록, 사용자별 주간 점수, 뱃지를 저장합니다.
"""

from django.conf import settings
from django.db import models


# 점수 규칙 (규칙 코드 1개 = 행 1개, 판정 로직은 services에서 코드로 구현)
class ScoreRule(models.Model):
    """
    규칙별 점수와 조건 값을 저장합니다. 값을 바꿔도 이미 기록된 점수는 바뀌지 않습니다.

    - rule_id: 규칙 식별자
    - code: 규칙 코드 (cooked / expiring_used / used_up / shared_done / badge_bonus,
      안 쓰는 코드: discarded / neglected)
    - name: 규칙 이름 (화면 표시용)
    - points: 기본 점수 (감점은 음수)
    - params: 조건 값 (예: {"min_days_after_created": 1, "use_first_ratio": 0.3})
    - is_active: 사용 여부 (False면 점수를 매기지 않음)
    - updated_at: 수정 시각
    """

    # 선택지 정의
    class Code(models.TextChoices):
        COOKED = "cooked", "요리 완료"
        EXPIRING_USED = "expiring_used", "선입재고 소진"
        USED_UP = "used_up", "재료 다 씀"
        SHARED_DONE = "shared_done", "나눔 완료"
        BADGE_BONUS = "badge_bonus", "뱃지 획득 보너스"
        DISCARDED = "discarded", "폐기"
        NEGLECTED = "neglected", "기한 경과 방치"

    # 필드 정의
    rule_id = models.BigAutoField(primary_key=True)
    code = models.CharField(max_length=30, unique=True, choices=Code.choices)
    name = models.CharField(max_length=50)
    points = models.SmallIntegerField()
    params = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "score_rule"

    def __str__(self):
        return f"{self.name} ({self.points:+d})"


# 점수 변화 기록 (점수가 바뀐 1회 = 행 1개)
class ScoreEvent(models.Model):
    """
    점수가 언제, 얼마나, 왜 바뀌었는지 기록합니다. 행은 수정·삭제하지 않습니다.

    - score_event_id: 점수 이벤트 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - week_start: 반영되는 주의 월요일 (취소는 원래 주)
    - effective_date: 반영 날짜 (한국 시간, 취소는 원래 날짜)
    - rule: 적용 규칙 (DB 컬럼명: rule_id)
    - delta: 실제 반영된 점수 (하루 가점 상한으로 잘렸으면 잘린 값)
    - reason_text: 화면 표시 사유 (예: 두부 1,800원어치 폐기)
    - item: 관련 재고 (DB 컬럼명: item_id, 방치 감점 추적용)
    - inventory_event: 출처 재고 이벤트 (DB 컬럼명: inventory_event_id)
    - completion: 요리 완료 점수의 출처 (DB 컬럼명: completion_id, 재료 점수는 비움)
    - reverted_score_event: 취소 대상 점수 이벤트 (DB 컬럼명: reverted_score_event_id, INV-07)
    - created_at: 발생 시각

    (post_id는 post 테이블이 생길 때 추가)
    """

    # 필드 정의: 식별자·연결
    score_event_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="score_events",
    )
    rule = models.ForeignKey(
        ScoreRule,
        on_delete=models.PROTECT,
        related_name="events",
    )
    item = models.ForeignKey(
        "inventory.InventoryItem",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="score_events",
    )
    inventory_event = models.ForeignKey(
        "inventory.InventoryEvent",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="score_events",
    )
    completion = models.ForeignKey(
        "recipes.RecipeCompletion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="score_events",
    )
    reverted_score_event = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reverts",
    )

    # 필드 정의: 점수·날짜
    week_start = models.DateField()
    effective_date = models.DateField()
    delta = models.SmallIntegerField()
    reason_text = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "score_event"
        ordering = ["created_at"]
        indexes = [
            models.Index(
                fields=["user", "week_start", "created_at"],
                name="idx_score_event_user_week",
            ),
        ]
        constraints = [
            # 배치 감점(방치)은 재료 1건당 하루 1회만 (배치를 다시 돌려도 중복 없음)
            models.UniqueConstraint(
                fields=["item", "rule", "effective_date"],
                condition=models.Q(inventory_event__isnull=True),
                name="uq_score_event_batch_once_a_day",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.delta:+d} · {self.reason_text}"


# 주간 점수 (사용자 1명 × 1주 = 행 1개)
class WeeklyScore(models.Model):
    """
    홈 게이지에 보여줄 이번 주 점수를 캐시합니다.
    그 주 첫 점수 이벤트 때 만들고, current_score = base_score + 그 주 delta 합계입니다.

    - weekly_score_id: 주간 점수 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - week_start: 주 시작일 (월요일)
    - base_score: 기본 점수 (기본값 50)
    - current_score: 현재 점수 (0~100으로 자르지 않고 실제 합계 저장)
    - is_finalized: 확정 여부 (월요일 배치)
    - final_score: 확정 점수
    - finalized_at: 확정 시각
    - updated_at: 수정 시각
    """

    # 필드 정의
    weekly_score_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="weekly_scores",
    )
    week_start = models.DateField()
    base_score = models.SmallIntegerField(default=50)
    current_score = models.IntegerField(default=50)
    is_finalized = models.BooleanField(default=False)
    final_score = models.IntegerField(null=True, blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "weekly_score"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "week_start"], name="uq_weekly_score_user_week"
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.week_start} · {self.current_score}점"


# 뱃지 종류 (뱃지 1개 = 행 1개, 판정 로직은 badge_services에서 코드로 구현)
class Badge(models.Model):
    """
    뱃지의 이름·조건 값·보너스 점수를 저장합니다. 값은 Admin에서 조정합니다. (ADM-04)

    - badge_id: 뱃지 식별자
    - code: 뱃지 코드 (판정 로직과 연결)
    - name: 뱃지 이름
    - description: 받는 조건 설명
    - icon: 그림 키 (화면에서 그림으로 바꿈)
    - category: 종류 (recipe: 요리를 연결한 글에 표시 / feature: 도감 / achievement: 프로필에 붙임)
    - badge_type: 받는 방식 (first: 한 번만 / weekly·streak: 주마다 한 번)
    - params: 조건 값 (예: {"days": 4})
    - bonus_points: 받을 때 주는 점수
    - sort_order: 화면에 보여 줄 순서
    - is_active: 사용 여부 (False면 새로 주지 않고 목록에서도 빠짐)
    """

    # 선택지 정의
    class Code(models.TextChoices):
        # 레시피
        WEEKLY_COOKED_DAYS = "weekly_cooked_days", "이번 주 요리한 날"
        WEEKLY_USE_FIRST = "weekly_use_first", "이번 주 먼저 쓸 재료 소진"
        USE_MANY = "use_many_at_once", "한 번에 여러 재료 소진"
        USE_FIRST_MANY = "use_first_at_once", "한 번에 먼저 쓸 재료 소진"
        # 기능
        FIRST_CAPTURE = "first_capture", "첫 캡처 등록"
        FIRST_COOK = "first_cook", "첫 요리 완료"
        FIRST_SHOPPING = "first_shopping", "첫 장보기 완료"
        FIRST_BRAG = "first_brag", "첫 자랑 글"
        FIRST_RECIPE_POST = "first_recipe_post", "첫 레시피 공유 글"
        FIRST_SHARE = "first_share", "첫 나눔 완료"
        # 업적
        COOK_10 = "cook_10", "요리 10회"
        COOK_30 = "cook_30", "요리 30회"
        COOK_50 = "cook_50", "요리 50회"
        USE_FIRST_10 = "use_first_10", "먼저 쓸 재료 10개"
        USE_FIRST_50 = "use_first_50", "먼저 쓸 재료 50개"
        SHARE_5 = "share_5", "나눔 5회"
        STREAK_SCORE = "streak_80_3weeks", "연속 점수"

    class Category(models.TextChoices):
        RECIPE = "recipe", "레시피"
        FEATURE = "feature", "기능"
        ACHIEVEMENT = "achievement", "업적"

    class BadgeType(models.TextChoices):
        FIRST = "first", "한 번만"
        WEEKLY = "weekly", "주간"
        STREAK = "streak", "연속"

    # 필드 정의
    badge_id = models.BigAutoField(primary_key=True)
    code = models.CharField(max_length=30, unique=True, choices=Code.choices)
    name = models.CharField(max_length=50)
    description = models.CharField(max_length=200)
    icon = models.CharField(max_length=100, blank=True, default="")
    category = models.CharField(max_length=15, choices=Category.choices, default=Category.FEATURE)
    badge_type = models.CharField(max_length=10, choices=BadgeType.choices)
    params = models.JSONField(default=dict, blank=True)
    bonus_points = models.PositiveSmallIntegerField(default=3)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "badge"
        ordering = ["sort_order", "badge_id"]

    def __str__(self):
        return self.name


# 받은 뱃지 (사용자가 뱃지를 1번 받으면 행 1개)
class UserBadge(models.Model):
    """
    - user_badge_id: 획득 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - badge: 뱃지 (DB 컬럼명: badge_id)
    - week_start: 받은 주의 월요일 (한 번만 받는 뱃지는 NULL)
    - completion: 레시피 뱃지를 받게 한 요리 (DB 컬럼명: completion_id, 그 요리를 연결한 글에 표시)
    - earned_at: 받은 시각
    """

    # 필드 정의
    user_badge_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_badges"
    )
    badge = models.ForeignKey(Badge, on_delete=models.PROTECT, related_name="user_badges")
    week_start = models.DateField(null=True, blank=True)
    completion = models.ForeignKey(
        "recipes.RecipeCompletion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="earned_badges",
    )
    earned_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "user_badge"
        ordering = ["-earned_at"]
        constraints = [
            # 주간·연속 뱃지는 한 주에 한 번
            models.UniqueConstraint(
                fields=["user", "badge", "week_start"], name="uq_user_badge_week"
            ),
            # 첫 달성 뱃지는 한 번만 (NULL끼리는 위 제약에 걸리지 않아서 따로 둠)
            models.UniqueConstraint(
                fields=["user", "badge"],
                condition=models.Q(week_start__isnull=True),
                name="uq_user_badge_once",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.badge_id}"

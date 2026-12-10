"""
재고 데이터 모델입니다.
사용자별 재고(구매 건 단위)의 현재 상태와 변경 이력을 저장합니다.
"""

from django.conf import settings
from django.db import models

from ingredients.models import Ingredient


# 재고 (사용자 1명의 재료 구매 1건)
class InventoryItem(models.Model):
    """
    재료별 남은 양, 보관 상태, 예상 소비기한을 관리합니다.
    같은 재료라도 구매일이 다르면 다른 행으로 저장하고, 화면에서만 묶어서 보여줍니다.

    - item_id: 재고 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - ingredient: 표준 재료 (DB 컬럼명: ingredient_id)
    - capture_item: 원본 인식 품목 (DB 컬럼명: capture_item_id, 직접 추가 시 NULL)
    - parent_item: 소분 전 원래 재고 (DB 컬럼명: parent_item_id, 소분한 새 건만)
    - purchase_date: 구매일
    - initial_quantity: 최초 수량 (presence 재료는 NULL)
    - remaining_quantity: 남은 수량 (presence 재료는 NULL, 0 이상)
    - unit: 표준 단위 (개 / g / ml, presence 재료는 NULL)
    - purchase_price: 구매 가격 (원, 미입력 시 NULL)
    - storage: 현재 보관 위치 (fridge / freezer / room)
    - is_opened: 개봉 여부 (기본값: False)
    - opened_at: 개봉일
    - expected_expiry_date: 예상 소비기한
    - expiry_source: 소비기한 산정 출처 (auto / manual)
    - status: 재고 상태 (active / used_up / discarded / shared / cancelled)
    - check_requested_at: "아직 있나요?" 확인 요청을 보낸 시각 (배치 중복 방지)
    - last_checked_at: 마지막 "아직 있나요?" 응답 시각
    - created_at: 등록 시각 (가점 조건 "등록 다음 날부터" 판단에 사용)
    - updated_at: 수정 시각
    """

    # 선택지 정의
    class ExpirySource(models.TextChoices):
        AUTO = "auto", "자동 계산"
        MANUAL = "manual", "직접 수정"

    class Status(models.TextChoices):
        ACTIVE = "active", "보관 중"
        USED_UP = "used_up", "다 씀"
        DISCARDED = "discarded", "버림"
        SHARED = "shared", "나눔 완료"
        CANCELLED = "cancelled", "등록 취소"

    # 필드 정의: 식별자·연결
    item_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="inventory_items",
    )
    ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        related_name="inventory_items",
    )
    capture_item = models.ForeignKey(
        "captures.CaptureItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_items",
    )
    parent_item = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="split_items",
    )

    # 필드 정의: 구매·수량
    purchase_date = models.DateField()
    initial_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    remaining_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    unit = models.CharField(max_length=5, null=True, blank=True)  # noqa: DJ001
    purchase_price = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    # 필드 정의: 보관·소비기한
    storage = models.CharField(
        max_length=10,
        choices=Ingredient.Storage.choices,
    )
    is_opened = models.BooleanField(default=False)
    opened_at = models.DateField(null=True, blank=True)
    expected_expiry_date = models.DateField()
    expiry_source = models.CharField(
        max_length=10,
        choices=ExpirySource.choices,
        default=ExpirySource.AUTO,
    )

    # 필드 정의: 상태·시각
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    check_requested_at = models.DateTimeField(null=True, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "inventory_item"
        ordering = ["expected_expiry_date"]
        indexes = [
            models.Index(
                fields=["user", "status", "expected_expiry_date"],
                name="idx_inv_user_status_expiry",
            ),
        ]
        constraints = [
            # 남은 수량은 0 이상 (presence 재료는 NULL 허용, 동시 차감 시 마지막 안전장치)
            models.CheckConstraint(
                condition=models.Q(remaining_quantity__isnull=True)
                | models.Q(remaining_quantity__gte=0),
                name="chk_inv_remaining_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.ingredient} ({self.purchase_date})"


# 재고 변경 이력 (재고 1건에 발생한 변경 1회)
class InventoryEvent(models.Model):
    """
    재고의 모든 변경을 이벤트로 기록합니다. 이벤트는 수정·삭제하지 않습니다.
    소비·폐기·나눔 금액을 발생 시점에 저장하여 리포트와 점수의 원천 데이터로 사용합니다.

    - event_id: 이벤트 식별자
    - item: 재고 (DB 컬럼명: item_id)
    - event_type: 이벤트 유형
      (created / consumed / adjusted / storage_changed / split /
       opened / used_up / discarded / shared / check_response / reverted)
    - usage_level: 사용량 선택 (all / half / little / count, consumed일 때만)
    - quantity_delta: 수량 변화량 (줄어들면 음수)
    - value_delta: 금액 변화량 (원, 소비·폐기·나눔 금액 스냅샷, 양을 늘리면 음수)
    - storage_before: 변경 전 보관 위치 (storage_changed·split일 때)
    - storage_after: 변경 후 보관 위치 (storage_changed·split일 때)
    - expiry_before: 변경 전 예상 소비기한
    - expiry_after: 변경 후 예상 소비기한
    - days_left: 이벤트 시점의 남은 일수 (기한이 지나면 음수, created는 등록 시점)
    - response: 확인 응답 (still_have / used_up / discarded, check_response일 때)
    - reverted_event: 취소 대상 이벤트 (DB 컬럼명: reverted_event_id, reverted일 때)
    - related_item: 소분 상대 재고 (DB 컬럼명: related_item_id, split일 때)
    - effective_date: 리포트 집계 날짜 (한국 시간, reverted는 원래 이벤트의 날짜)
    - created_at: 발생 시각

    (completion_id·post_id는 recipe_completion·post 테이블이 생길 때 추가)
    """

    # 선택지 정의
    class EventType(models.TextChoices):
        CREATED = "created", "등록"
        CONSUMED = "consumed", "레시피 차감"
        ADJUSTED = "adjusted", "남은 양 수정"
        STORAGE_CHANGED = "storage_changed", "보관 위치 변경"
        SPLIT = "split", "소분"
        OPENED = "opened", "개봉"
        USED_UP = "used_up", "다 씀"
        DISCARDED = "discarded", "버림"
        SHARED = "shared", "나눔 완료"
        CHECK_RESPONSE = "check_response", "기한 경과 확인 응답"
        REVERTED = "reverted", "처리 취소"

    class UsageLevel(models.TextChoices):
        ALL = "all", "다 씀"
        HALF = "half", "절반"
        LITTLE = "little", "조금"
        COUNT = "count", "개수 입력"

    class Response(models.TextChoices):
        STILL_HAVE = "still_have", "아직 있어요"
        USED_UP = "used_up", "다 먹었어요"
        DISCARDED = "discarded", "버렸어요"

    # 필드 정의: 식별자·연결
    event_id = models.BigAutoField(primary_key=True)
    item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        related_name="events",
    )
    reverted_event = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reverts",
    )
    related_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="related_events",
    )

    # 필드 정의: 변경 내용
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    usage_level = models.CharField(  # noqa: DJ001
        max_length=10,
        choices=UsageLevel.choices,
        null=True,
        blank=True,
    )
    quantity_delta = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    value_delta = models.IntegerField(null=True, blank=True)

    # 필드 정의: 보관·소비기한 변화
    storage_before = models.CharField(  # noqa: DJ001
        max_length=10,
        choices=Ingredient.Storage.choices,
        null=True,
        blank=True,
    )
    storage_after = models.CharField(  # noqa: DJ001
        max_length=10,
        choices=Ingredient.Storage.choices,
        null=True,
        blank=True,
    )
    expiry_before = models.DateField(null=True, blank=True)
    expiry_after = models.DateField(null=True, blank=True)
    days_left = models.SmallIntegerField(null=True, blank=True)

    # 필드 정의: 확인 응답·시각
    response = models.CharField(  # noqa: DJ001
        max_length=15,
        choices=Response.choices,
        null=True,
        blank=True,
    )
    # 리포트는 이 날짜로 집계 (취소 이벤트도 원래 날짜에 반영되도록 created_at과 따로 둠)
    effective_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "inventory_event"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["item", "created_at"], name="idx_inventory_event_item"),
            models.Index(
                fields=["event_type", "effective_date"],
                name="idx_inventory_event_type_date",
            ),
        ]

    def __str__(self):
        return f"{self.item_id} · {self.get_event_type_display()} ({self.created_at:%Y-%m-%d})"

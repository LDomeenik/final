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
    재료별 넣은 날짜와 있음/없음을 관리합니다. (v2: 선입재고)
    같은 재료라도 다시 사면 다른 행으로 저장하고, 화면에서 칩 하나로 묶어서 보여줍니다.

    - item_id: 재고 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - ingredient: 표준 재료 (DB 컬럼명: ingredient_id, 그룹의 대표 표준 재료)
    - capture_item: 원본 인식 품목 (DB 컬럼명: capture_item_id, 직접 추가 시 NULL)
    - purchase_date: 넣은 날짜 (선입 기준, 미래 불가)
    - is_frozen: 얼려 둔 재료인지 (먼저 쓸 재료 순서에 사용, 기본값: False)
    - status: 재고 상태 (active / used_up / shared / cancelled, discarded는 v2에서 새로 만들지 않음)
    - created_at: 등록 시각 (가점 조건 "등록 다음 날부터" 판단에 사용)
    - updated_at: 수정 시각
    """

    # 선택지 정의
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

    # 필드 정의: 넣은 날짜·얼림·상태·시각
    purchase_date = models.DateField()
    is_frozen = models.BooleanField(default=False)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "inventory_item"
        ordering = ["purchase_date", "item_id"]
        indexes = [
            # 내 재료·먼저 쓸 재료 조회용
            models.Index(
                fields=["user", "status", "purchase_date"],
                name="idx_inv_user_status_date",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} · {self.ingredient} ({self.purchase_date})"


# 재고 변경 이력 (재고 1건에 발생한 변경 1회)
class InventoryEvent(models.Model):
    """
    재고의 모든 변경을 이벤트로 기록합니다. 이벤트는 수정·삭제하지 않습니다.
    레시피 소비(consumed)와 그냥 없앤 것(turned_off)을 구분해 점수·뱃지·분석의 원천 데이터로 씁니다.

    - event_id: 이벤트 식별자
    - item: 재고 (DB 컬럼명: item_id)
    - event_type: 이벤트 유형 (v2: created / consumed / used_up / turned_off / shared / reverted,
      v1 값은 남기되 새로 만들지 않음)
    - completion: 요리 완료 (DB 컬럼명: completion_id, consumed일 때)
    - reverted_event: 취소 대상 이벤트 (DB 컬럼명: reverted_event_id, reverted일 때)
    - effective_date: 점수·집계 날짜 (한국 시간, reverted는 원래 이벤트의 날짜)
    - created_at: 발생 시각

    (post_id는 post 테이블이 생길 때 추가)
    """

    # 선택지 정의 (v2: created / consumed / used_up / turned_off / shared / reverted)
    class EventType(models.TextChoices):
        CREATED = "created", "등록"
        CONSUMED = "consumed", "레시피 차감"
        TURNED_OFF = "turned_off", "칩 끄기"
        ADJUSTED = "adjusted", "남은 양 수정"
        STORAGE_CHANGED = "storage_changed", "보관 위치 변경"
        SPLIT = "split", "소분"
        OPENED = "opened", "개봉"
        USED_UP = "used_up", "다 씀"
        DISCARDED = "discarded", "버림"
        SHARED = "shared", "나눔 완료"
        CHECK_RESPONSE = "check_response", "기한 경과 확인 응답"
        REVERTED = "reverted", "처리 취소"

    # 필드 정의: 식별자·연결
    event_id = models.BigAutoField(primary_key=True)
    item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        related_name="events",
    )
    completion = models.ForeignKey(
        "recipes.RecipeCompletion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="events",
    )
    reverted_event = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reverts",
    )

    # 필드 정의: 변경 내용·시각
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    # 점수·집계는 이 날짜로 (취소 이벤트도 원래 날짜에 반영되도록 created_at과 따로 둠)
    effective_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "inventory_event"
        # 시각이 같으면 먼저 저장한 이벤트부터
        ordering = ["created_at", "event_id"]
        indexes = [
            models.Index(fields=["item", "created_at"], name="idx_inventory_event_item"),
            models.Index(
                fields=["event_type", "effective_date"],
                name="idx_inventory_event_type_date",
            ),
        ]

    def __str__(self):
        return f"{self.item_id} · {self.get_event_type_display()} ({self.created_at:%Y-%m-%d})"

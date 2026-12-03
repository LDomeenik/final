"""
입력 데이터 모델입니다.
결제내역 캡처 이미지와 LLM 인식 결과(원본 / 사용자 확정본)를 저장합니다.
"""

from django.conf import settings
from django.db import models

from ingredients.models import Ingredient


# 캡처 (결제내역 이미지 1장)
class Capture(models.Model):
    """
    캡처 이미지 경로와 인식 처리 상태, 주문 단위 금액을 관리합니다.
    LLM 응답 원본과 모델 정보를 보존하여 프롬프트·모델 변경 시 비교에 활용합니다.

    - capture_id: 캡처 식별자
    - user: 사용자 (DB 컬럼명: user_id)
    - image_path: 이미지 저장 경로 (외부 스토리지)
    - platform: 인식된 구매처 (예: coupang, kurly)
    - purchase_date: 인식된 구매일 (인식 실패 시 NULL)
    - order_total_amount: 총 결제 금액 (원, 품목 합계 검증용)
    - order_discount_amount: 주문 단위 할인 금액 (원, 쿠폰·즉시할인 등)
    - delivery_fee: 배송비 (원)
    - status: 처리 상태 (uploaded / recognized / confirmed / failed)
    - llm_model: 사용한 모델명
    - prompt_version: 프롬프트 버전
    - llm_response: LLM 응답 원본 (JSON)
    - error_message: 실패 사유
    - created_at: 업로드 시각
    - confirmed_at: 사용자 확정 시각
    """

    # 선택지 정의
    class Status(models.TextChoices):
        UPLOADED = "uploaded", "업로드됨"
        RECOGNIZED = "recognized", "인식 완료"
        CONFIRMED = "confirmed", "확정"
        FAILED = "failed", "실패"

    # 필드 정의: 식별자·이미지
    capture_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="captures",
    )
    image_path = models.CharField(max_length=300)

    # 필드 정의: 인식된 주문 정보
    platform = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    purchase_date = models.DateField(null=True, blank=True)
    order_total_amount = models.PositiveIntegerField(null=True, blank=True)
    order_discount_amount = models.PositiveIntegerField(null=True, blank=True)
    delivery_fee = models.PositiveIntegerField(null=True, blank=True)

    # 필드 정의: 처리 상태·LLM 기록
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.UPLOADED,
    )
    llm_model = models.CharField(max_length=50, null=True, blank=True)  # noqa: DJ001
    prompt_version = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    llm_response = models.JSONField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)  # noqa: DJ001

    # 필드 정의: 시각
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    # 데이터베이스 정의
    class Meta:
        db_table = "capture"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.capture_id} · {self.user_id} ({self.get_status_display()})"


# 인식 품목 (캡처 1장에서 인식된 상품 1개)
class CaptureItem(models.Model):
    """
    인식 원본(predicted_*)과 사용자 확정값(confirmed_*)을 한 행에 함께 저장합니다.
    두 값을 비교하여 상품명·정규화·수량·가격 인식 정확도를 측정합니다.

    - capture_item_id: 인식 품목 식별자
    - capture: 캡처 (DB 컬럼명: capture_id)
    - raw_product_name: 인식된 상품명 원문
    - raw_quantity_text: 인식된 수량 원문 (예: 2L x 6, 30구)
    - predicted_ingredient: 예측 표준 재료 (DB 컬럼명: predicted_ingredient_id, 정규화 실패 시 NULL)
    - predicted_quantity: 예측 수량 (표준 단위 기준)
    - predicted_unit: 예측 단위 (개 / g / ml)
    - predicted_price: 예측 품목 결제 금액 (원)
    - confirmed_ingredient: 확정 표준 재료 (DB 컬럼명: confirmed_ingredient_id)
    - confirmed_quantity: 확정 수량
    - confirmed_unit: 확정 단위
    - confirmed_price: 확정 품목 결제 금액 (원)
    - confirmed_storage: 확정 보관 위치 (fridge / freezer / room)
    - is_excluded: 식재료 아님으로 제외 (기본값: False)

    predicted_*는 인식 직후 저장하고 수정하지 않습니다.
    confirmed_*는 사용자가 확인 화면에서 저장할 때 채웁니다.
    """

    # 필드 정의: 식별자·원문
    capture_item_id = models.BigAutoField(primary_key=True)
    capture = models.ForeignKey(
        Capture,
        on_delete=models.CASCADE,
        related_name="items",
    )
    raw_product_name = models.CharField(max_length=200)
    raw_quantity_text = models.CharField(  # noqa: DJ001
        max_length=50,
        null=True,
        blank=True,
    )

    # 필드 정의: 인식 원본 (predicted_*)
    predicted_ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="predicted_capture_items",
    )
    predicted_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    predicted_unit = models.CharField(max_length=5, null=True, blank=True)  # noqa: DJ001
    predicted_price = models.PositiveIntegerField(null=True, blank=True)

    # 필드 정의: 사용자 확정값 (confirmed_*)
    confirmed_ingredient = models.ForeignKey(
        Ingredient,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="confirmed_capture_items",
    )
    confirmed_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    confirmed_unit = models.CharField(max_length=5, null=True, blank=True)  # noqa: DJ001
    confirmed_price = models.PositiveIntegerField(null=True, blank=True)
    confirmed_storage = models.CharField(  # noqa: DJ001
        max_length=10,
        choices=Ingredient.Storage.choices,
        null=True,
        blank=True,
    )
    is_excluded = models.BooleanField(default=False)

    # 데이터베이스 정의
    class Meta:
        db_table = "capture_item"
        ordering = ["capture_item_id"]

    def __str__(self):
        return f"{self.capture_id} · {self.raw_product_name}"

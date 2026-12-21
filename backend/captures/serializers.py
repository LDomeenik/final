"""
캡처 API(INV-01)의 입력 검증과 응답 형식입니다.
"""

from django.core.files.storage import default_storage
from rest_framework import serializers

from .models import Capture

# 인식 실패 시 화면에 보여 줄 문구 (자세한 사유는 capture.error_message에 남김)
FAILED_MESSAGE = "캡처를 읽지 못했어요. 다시 시도해 주세요."
TIMEOUT_MESSAGE = "인식 시간이 초과됐어요. 다시 시도해 주세요."


# 업로드 요청의 선택 값 (이미지 자체는 services.read_capture_image에서 확인)
class CaptureUploadSerializer(serializers.Serializer):
    allow_duplicate = serializers.BooleanField(required=False, default=False)


# 캡처·인식 결과 (POST /captures/, GET /captures/{id}/, retry 공통)
class CaptureSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    error_message = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()
    warnings = serializers.SerializerMethodField()

    class Meta:
        model = Capture
        fields = [
            "capture_id",
            "status",
            "image_url",
            "platform",
            "purchase_date",
            "error_message",
            "items",
            "warnings",
        ]

    # 원본 삭제(확정 7일 뒤) 후에는 null, 개발 서버 주소가 프론트와 달라서 전체 주소로
    def get_image_url(self, capture):
        if not capture.image_path:
            return None
        url = default_storage.url(capture.image_path)
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url

    def get_error_message(self, capture):
        if capture.status != Capture.Status.FAILED:
            return None
        if "timed out" in (capture.error_message or "").lower():
            return TIMEOUT_MESSAGE
        return FAILED_MESSAGE

    def get_items(self, capture):
        return [
            {
                "capture_item_id": item.capture_item_id,
                "raw_product_name": item.raw_product_name,
                "is_food": item.predicted_is_food,
                "predicted_ingredient": ingredient_summary(item.predicted_ingredient),
                "confirmed_ingredient": ingredient_summary(item.confirmed_ingredient),
                "is_excluded": item.is_excluded,
            }
            for item in capture.items.all()
        ]

    # 확인 화면 안내: 품목을 하나도 찾지 못함 → 직접 추가 버튼
    def get_warnings(self, capture):
        if capture.status == Capture.Status.RECOGNIZED and not capture.items.all():
            return ["no_items_found"]
        return []


def ingredient_summary(ingredient):
    if ingredient is None:
        return None
    return {
        "ingredient_id": ingredient.ingredient_id,
        "ingredient_name": ingredient.ingredient_name,
        "group_id": ingredient.group_id,
        "group_name": ingredient.group.group_name,
    }

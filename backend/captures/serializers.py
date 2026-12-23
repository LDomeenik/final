"""
캡처 API(INV-01·02)의 입력 검증과 응답 형식입니다.
"""

from django.core.files.storage import default_storage
from django.utils import timezone
from rest_framework import serializers

from ingredients.models import Ingredient, IngredientGroup
from inventory.services import get_representative_ingredient

from .models import Capture
from .services import get_registered_item_ids

# 인식 실패 시 화면에 보여 줄 문구 (자세한 사유는 capture.error_message에 남김)
FAILED_MESSAGE = "캡처를 읽지 못했어요. 다시 시도해 주세요."
TIMEOUT_MESSAGE = "인식 시간이 초과됐어요. 다시 시도해 주세요."


# 업로드 요청의 선택 값 (이미지 자체는 services.read_capture_image에서 확인)
class CaptureUploadSerializer(serializers.Serializer):
    allow_duplicate = serializers.BooleanField(required=False, default=False)


# 확정 요청의 품목 1개 (POST /captures/{id}/confirm/)
class CaptureConfirmItemSerializer(serializers.Serializer):
    """
    - capture_item_id: 인식 품목 ID (이 캡처의 품목인지는 services.confirm_capture에서 확인)
    - is_excluded: True면 재고로 넣지 않음 (재료는 보내지 않아도 됨)
    - ingredient_id: 표준 재료 ID (예측한 재료를 그대로 쓸 때)
    - group_id: 재료 그룹 ID (검색으로 바꿨을 때, 그룹의 대표 표준 재료로 저장)
    - is_frozen: 얼린 재료인지 (보내지 않으면 인식한 값)
    제외하지 않은 품목은 ingredient_id와 group_id 중 하나만 보냄
    """

    capture_item_id = serializers.IntegerField()
    is_excluded = serializers.BooleanField()
    ingredient_id = serializers.PrimaryKeyRelatedField(
        queryset=Ingredient.objects.all(),
        source="ingredient",
        required=False,
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )
    group_id = serializers.PrimaryKeyRelatedField(
        queryset=IngredientGroup.objects.all(),
        source="group",
        required=False,
        error_messages={
            "does_not_exist": "목록에 없는 재료예요.",
            "incorrect_type": "재료 ID가 올바르지 않아요.",
        },
    )

    is_frozen = serializers.BooleanField(required=False)

    # 서비스 함수가 받을 모양으로 정리 (그룹은 대표 표준 재료로 바꿈)
    def validate(self, attrs):
        row = {"capture_item_id": attrs["capture_item_id"], "is_excluded": attrs["is_excluded"]}
        if row["is_excluded"]:
            return row

        ingredient = attrs.get("ingredient")
        group = attrs.get("group")
        if ingredient is None and group is None:
            raise serializers.ValidationError({"ingredient_id": "재료를 선택해 주세요."})
        if ingredient is not None and group is not None:
            raise serializers.ValidationError(
                {"ingredient_id": "재료 그룹과 표준 재료 중 하나만 보내 주세요."}
            )

        if group is not None:
            ingredient = get_representative_ingredient(group)
            if ingredient is None:
                raise serializers.ValidationError({"group_id": "목록에 없는 재료예요."})
        return {**row, "ingredient": ingredient, "is_frozen": attrs.get("is_frozen")}


# 확정 요청 전체
class CaptureConfirmSerializer(serializers.Serializer):
    """
    - purchase_date: 사용자가 확인한 구매일 (미래 불가)
    - items: 캡처의 모든 품목 (제외한 품목도 포함)
    """

    purchase_date = serializers.DateField()
    items = CaptureConfirmItemSerializer(many=True)

    def validate_purchase_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("구매일은 오늘보다 늦은 날짜로 정할 수 없어요.")
        return value


# 추가 등록 요청의 품목 1개: 확정 요청과 같지만 항상 "넣기"라서 is_excluded를 받지 않음
class CaptureAddItemSerializer(CaptureConfirmItemSerializer):
    is_excluded = serializers.HiddenField(default=False)


# 추가 등록 요청 전체 (POST /captures/{id}/add-items/)
class CaptureAddItemsSerializer(serializers.Serializer):
    """
    - items: 추가로 넣을 품목만 (1개 이상)
    """

    items = CaptureAddItemSerializer(many=True, allow_empty=False)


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

    # is_registered: 이미 재고로 넣은 품목 (확인 화면에서 잠금)
    def get_items(self, capture):
        registered_ids = get_registered_item_ids(capture)
        return [
            {
                "capture_item_id": item.capture_item_id,
                "raw_product_name": item.raw_product_name,
                "is_food": item.predicted_is_food,
                "is_frozen": item.predicted_is_frozen,
                "predicted_ingredient": ingredient_summary(item.predicted_ingredient),
                "confirmed_ingredient": ingredient_summary(item.confirmed_ingredient),
                "is_excluded": item.is_excluded,
                "is_registered": item.capture_item_id in registered_ids,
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

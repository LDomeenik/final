"""
캡처 API입니다. (INV-01·02)
입력 확인·저장·인식·확정은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from scores.badge_services import award_badges, summarize_awarded

from .models import Capture, CaptureItem
from .serializers import (
    CaptureAddItemsSerializer,
    CaptureConfirmSerializer,
    CaptureSerializer,
    CaptureUploadSerializer,
)
from .services import (
    add_capture_items,
    confirm_capture,
    has_same_order,
    retry_capture,
    upload_capture,
)

# 품목과 재료(그룹 이름까지)를 한 번에 불러오기
ITEMS = Prefetch(
    "items",
    queryset=CaptureItem.objects.select_related(
        "predicted_ingredient__group", "confirmed_ingredient__group"
    ),
)


def capture_response(request, capture, status_code=status.HTTP_200_OK):
    capture = Capture.objects.prefetch_related(ITEMS).get(pk=capture.pk)
    return Response(
        CaptureSerializer(capture, context={"request": request}).data, status=status_code
    )


# 내 캡처 하나 (다른 사람의 캡처는 404)
def get_my_capture(request, capture_id):
    return get_object_or_404(Capture, capture_id=capture_id, user=request.user)


# 만든 재고 요약 (확정·추가 등록 응답, event_id는 되돌리기용)
def created_item_summaries(created_items):
    return [
        {
            "item_id": item.item_id,
            "event_id": item.created_event_id,
            "ingredient_name": item.ingredient.ingredient_name,
            "purchase_date": item.purchase_date,
        }
        for item in created_items
    ]


# 캡처 업로드·인식 (POST /captures/, 인식에 실패해도 201로 failed 상태를 돌려줌)
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def capture_create(request):
    options = CaptureUploadSerializer(data=request.data)
    options.is_valid(raise_exception=True)

    capture = upload_capture(
        request.user,
        request.FILES.get("image"),
        allow_duplicate=options.validated_data["allow_duplicate"],
    )
    return capture_response(request, capture, status.HTTP_201_CREATED)


# 캡처·인식 결과 조회 (GET /captures/{id}/, 새로고침해도 확인 화면을 다시 그릴 수 있게)
@api_view(["GET"])
def capture_detail(request, capture_id):
    return capture_response(request, get_my_capture(request, capture_id))


# 인식 재시도 (POST /captures/{id}/retry/, 실패한 캡처만)
@api_view(["POST"])
def capture_retry(request, capture_id):
    capture = retry_capture(get_my_capture(request, capture_id))
    return capture_response(request, capture)


# 인식 결과 확정·재고 저장 (POST /captures/{id}/confirm/)
@api_view(["POST"])
def capture_confirm(request, capture_id):
    capture = get_my_capture(request, capture_id)
    serializer = CaptureConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    created_items = confirm_capture(capture, **serializer.validated_data)
    return Response(
        {
            "capture_id": capture.capture_id,
            "status": Capture.Status.CONFIRMED,
            "created_items": created_item_summaries(created_items),
            "warnings": ["possible_duplicate_order"] if has_same_order(capture) else [],
            "badges_earned": summarize_awarded(award_badges(request.user)),
        },
        status=status.HTTP_201_CREATED,
    )


# 빠뜨린 품목 추가 등록 (POST /captures/{id}/add-items/, 확정한 캡처만)
@api_view(["POST"])
def capture_add_items(request, capture_id):
    capture = get_my_capture(request, capture_id)
    serializer = CaptureAddItemsSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    created_items = add_capture_items(capture, serializer.validated_data["items"])
    return Response(
        {
            "capture_id": capture.capture_id,
            "created_items": created_item_summaries(created_items),
            "badges_earned": summarize_awarded(award_badges(request.user)),
        },
        status=status.HTTP_201_CREATED,
    )

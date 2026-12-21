"""
캡처 API입니다. (INV-01)
입력 확인·저장·인식은 services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from .models import Capture, CaptureItem
from .serializers import CaptureSerializer, CaptureUploadSerializer
from .services import retry_capture, upload_capture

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

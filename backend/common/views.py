from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import ImageUploadSerializer
from .uploads import get_image_url, save_image


# 서버 상태 확인
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """
    서버가 동작하는지 확인합니다. (로그인 없이 호출 가능)

    - 응답: {"status": "ok"}
    """

    return Response({"status": "ok"})


# 이미지 업로드 (POST /uploads/images/, 로그인 필요)
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def image_upload(request):
    """
    - image: jpg·png·webp 파일
    - purpose: post / profile / recipe_step / chat (profile 5MB, 나머지 10MB 이하)
    - 응답: {"image_path": 작성 API에 보낼 경로, "url": 미리 보기 주소}
    """

    serializer = ImageUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    path = save_image(
        request.user, request.FILES.get("image"), serializer.validated_data["purpose"]
    )
    return Response(
        {"image_path": path, "url": get_image_url(path, request)},
        status=status.HTTP_201_CREATED,
    )

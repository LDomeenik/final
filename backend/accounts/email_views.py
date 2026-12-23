"""
회원가입 이메일 인증 API입니다. (AUTH-01, 로그인 없이 호출)
"""

from django.conf import settings
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from .email_services import CODE_VALID_FOR, RESEND_AFTER, send_verification_code, verify_code
from .serializers import EmailCodeSendSerializer, EmailCodeVerifySerializer


# 메일 보내기는 더 적게 (모르는 사람들에게 메일을 계속 보내는 일을 막음)
class EmailSendThrottle(AnonRateThrottle):
    scope = "email_send"
    rate = "20/hour"


# 인증번호 보내기
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EmailSendThrottle])
def send_code(request):
    """
    - is_console: 메일 설정이 없어서 번호를 백엔드 터미널에 출력했는지 (개발용)
    """

    serializer = EmailCodeSendSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    send_verification_code(serializer.validated_data["email"])
    return Response(
        {
            "expires_in": CODE_VALID_FOR.seconds,
            "resend_after": RESEND_AFTER.seconds,
            "is_console": settings.EMAIL_BACKEND.endswith("console.EmailBackend"),
        }
    )


# 인증번호 확인
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def verify(request):
    serializer = EmailCodeVerifySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response({"email_token": verify_code(**serializer.validated_data)})

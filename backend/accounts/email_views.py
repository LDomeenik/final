"""
이메일 인증(AUTH-01)과 비밀번호 찾기(AUTH-07) API입니다. (로그인 없이 호출)
"""

from django.conf import settings
from django.db import transaction
from rest_framework import status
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
from .serializers import (
    EmailCodeSendSerializer,
    EmailCodeVerifySerializer,
    PasswordResetCodeSerializer,
    PasswordResetSerializer,
)
from .services import blacklist_all_tokens


# 메일 보내기는 더 적게 (모르는 사람들에게 메일을 계속 보내는 일을 막음)
class EmailSendThrottle(AnonRateThrottle):
    scope = "email_send"
    rate = "20/hour"


# 인증번호를 보내고 응답 만들기 (회원가입·비밀번호 찾기 공용)
def send_code_response(email, purpose):
    """
    - is_console: 메일 설정이 없어서 번호를 백엔드 터미널에 출력했는지 (개발용)
    """

    send_verification_code(email, purpose)
    return Response(
        {
            "expires_in": CODE_VALID_FOR.seconds,
            "resend_after": RESEND_AFTER.seconds,
            "is_console": settings.EMAIL_BACKEND.endswith("console.EmailBackend"),
        }
    )


# 회원가입 인증번호 보내기 (POST /auth/email/send-code/)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EmailSendThrottle])
def send_code(request):
    serializer = EmailCodeSendSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return send_code_response(serializer.validated_data["email"], "회원가입")


# 인증번호 확인 (POST /auth/email/verify-code/, 회원가입·비밀번호 찾기 공용)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def verify(request):
    serializer = EmailCodeVerifySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return Response({"email_token": verify_code(**serializer.validated_data)})


# 비밀번호 찾기 인증번호 보내기 (POST /auth/password-reset/send-code/)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([EmailSendThrottle])
def send_reset_code(request):
    serializer = PasswordResetCodeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    return send_code_response(serializer.validated_data["email"], "비밀번호 찾기")


# 새 비밀번호 정하기 (POST /auth/password-reset/, 로그인해 둔 기기는 모두 로그아웃)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def reset_password(request):
    serializer = PasswordResetSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.validated_data["user"]

    with transaction.atomic():
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        blacklist_all_tokens(user)

    return Response(status=status.HTTP_204_NO_CONTENT)

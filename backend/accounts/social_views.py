"""
소셜 로그인 API입니다. (AUTH-06, 로그인 없이 호출)
"""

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

from .serializers import SocialLoginSerializer, SocialSignupSerializer
from .social_clients import fetch_provider_uid, get_authorize_url, get_enabled_providers
from .social_services import (
    create_social_user,
    find_social_user,
    make_signup_token,
    read_signup_token,
)
from .views import login_response


# 쓸 수 있는 소셜 로그인과 각 로그인 화면 주소 (GET /auth/social/)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def social_provider_list(request):
    results = [
        {"provider": name, "authorize_url": get_authorize_url(name)}
        for name in get_enabled_providers()
    ]
    return Response({"results": results})


# 소셜 로그인 (POST /auth/social/{provider}/)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def social_login(request, provider):
    """
    - 가입한 사람: 로그인과 같은 응답 + is_new=false
    - 처음 온 사람: is_new=true, signup_token (닉네임을 정해 가입 API로)
    """

    serializer = SocialLoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    uid = fetch_provider_uid(provider, **serializer.validated_data)

    user = find_social_user(provider, uid)
    if user is None:
        return Response({"is_new": True, "signup_token": make_signup_token(provider, uid)})
    return Response({"is_new": False, **login_response(user, request)})


# 소셜 가입 (POST /auth/social/signup/, 가입 즉시 로그인 상태)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def social_signup(request):
    serializer = SocialSignupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    provider, uid = read_signup_token(data["signup_token"])
    user = create_social_user(provider, uid, data["nickname"], data.get("region"))
    return Response(login_response(user, request), status=status.HTTP_201_CREATED)

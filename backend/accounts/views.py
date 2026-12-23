from django.contrib.auth.models import update_last_login
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models.functions import Collate
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from common.exceptions import InvalidCredentials
from common.uploads import get_image_url

from .follow_services import change_visibility, get_follow_requests
from .models import Region, User
from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    MeUpdateSerializer,
    PasswordChangeSerializer,
    SignupSerializer,
    WithdrawSerializer,
    get_nickname_error,
    region_summary,
)
from .services import blacklist_all_tokens, withdraw_user


# 시·군·구 목록 (회원가입 지역 선택용)
@api_view(["GET"])
@authentication_classes([])  # 만료된 access가 붙어 와도 401을 내지 않음
@permission_classes([AllowAny])
def region_list(request):
    """
    사용 중인 시·군·구를 시·도별로 묶어 한 번에 반환합니다. (로그인 없이 호출 가능)

    - 응답: {"results": [{"sido_name", "sigungu": [{"region_code", "sigungu_name"}]}]}
    """

    regions = Region.objects.filter(is_active=True).order_by(
        # DB 기본 정렬(en_US)은 한글이 가나다순이 아니라서, 글자 코드 순서(C)로 정렬
        Collate("sido_name", "C"),
        Collate("sigungu_name", "C"),
    )

    # 1. 시·도명을 키로 해서 시·군·구를 모음
    grouped = {}
    for region in regions:
        if region.sido_name not in grouped:
            grouped[region.sido_name] = []

        sigungu = {
            "region_code": region.region_code,
            "sigungu_name": region.sigungu_name,
        }
        grouped[region.sido_name].append(sigungu)

    # 2. 명세의 응답 모양으로 옮겨 담음
    results = []
    for sido_name, sigungu_list in grouped.items():
        sido = {
            "sido_name": sido_name,
            "sigungu": sigungu_list,
        }
        results.append(sido)

    return Response({"results": results})


# 이메일 중복 확인 (회원가입 입력칸용)
@api_view(["GET"])
@authentication_classes([])  # 만료된 access가 붙어 와도 401을 내지 않음
@permission_classes([AllowAny])
def check_email(request):
    """
    이메일 형식과 사용 여부를 확인합니다. (로그인 없이 호출 가능)

    - 요청: ?email=jongyun@example.com
    - 응답: {"available": true/false, "message": 화면에 보여줄 문구}
    """

    email = request.query_params.get("email", "").strip()

    # 1. 형식 확인 (빈 값도 여기서 걸림)
    try:
        validate_email(email)
    except ValidationError:
        return Response({"available": False, "message": "이메일 형식을 확인해 주세요."})

    # 2. 중복 확인 (대소문자만 다른 이메일도 같은 것으로 봄)
    if User.objects.filter(email__iexact=email).exists():
        return Response({"available": False, "message": "이미 사용 중인 이메일이에요."})

    return Response({"available": True, "message": "사용할 수 있는 이메일이에요."})


# 닉네임 중복 확인 (회원가입 입력칸용)
@api_view(["GET"])
@authentication_classes([])  # 만료된 access가 붙어 와도 401을 내지 않음
@permission_classes([AllowAny])
def check_nickname(request):
    """
    닉네임 길이와 사용 여부를 확인합니다. (로그인 없이 호출 가능)

    - 요청: ?nickname=냉장고지킴이
    - 응답: {"available": true/false, "message": 화면에 보여줄 문구}
    """

    nickname = request.query_params.get("nickname", "").strip()

    # 1. 길이 확인 (2~20글자)
    if len(nickname) < 2 or len(nickname) > 20:
        return Response({"available": False, "message": "닉네임은 2~20자로 입력해 주세요."})

    # 2. 중복 확인
    error = get_nickname_error(nickname)
    if error:
        return Response({"available": False, "message": error})

    return Response({"available": True, "message": "사용할 수 있는 닉네임이에요."})


# 응답에 담을 사용자 기본 정보 (회원가입·로그인·내 정보 공용)
def user_summary(user, request):
    return {
        "id": user.id,
        "email": user.email,
        "nickname": user.nickname,
        "profile_image_url": get_image_url(user.profile_image_path, request),
        "region": region_summary(user.region),
        "has_password": user.has_usable_password(),  # 소셜로 가입했으면 false
    }


# 로그인 응답: 사용자 정보 + 새로 발급한 토큰 (이메일·소셜 로그인 공용, 마지막 로그인 시각도 기록)
def login_response(user, request):
    update_last_login(None, user)
    refresh = RefreshToken.for_user(user)
    return {
        "user": user_summary(user, request),
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


# 회원가입 (가입 즉시 로그인 상태가 되도록 토큰까지 발급)
@api_view(["POST"])
@authentication_classes([])  # 만료된 access가 붙어 와도 401을 내지 않음
@permission_classes([AllowAny])
def signup(request):
    # 1. 입력 검사 (불합격이면 여기서 바로 400 응답)
    serializer = SignupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    # 2. 사용자 저장 + 토큰 발급 (둘 중 하나라도 실패하면 둘 다 취소)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email=data["email"],
                password=data["password"],
                nickname=data["nickname"],
                region=data.get("region_code"),
                household_size=data.get("household_size"),
                preferred_cuisines=data.get("preferred_cuisines", []),
            )
            refresh = RefreshToken.for_user(user)
    except IntegrityError:
        # 검사 통과 후 저장 사이에 같은 이메일·닉네임이 먼저 가입된 경우
        raise serializers.ValidationError("이미 사용 중인 이메일 또는 닉네임이에요.")

    # 3. 명세의 응답 모양으로 옮겨 담음
    return Response(
        {
            "user": user_summary(user, request),
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
        status=status.HTTP_201_CREATED,
    )


# 로그인
@api_view(["POST"])
@authentication_classes([])  # 만료된 access가 붙어 와도 401을 내지 않음
@permission_classes([AllowAny])
def login(request):
    # 1. 입력 검사 (빈 값이면 400)
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    email = serializer.validated_data["email"]
    password = serializer.validated_data["password"]

    # 2. 사용자 확인 (어느 쪽이 틀렸는지 알려 주지 않도록 실패는 한 가지로 통일)
    user = User.objects.filter(email__iexact=email).first()
    if user is None or not user.is_active or not user.check_password(password):
        raise InvalidCredentials()

    # 3. 마지막 로그인 시각 기록 + 토큰 발급
    return Response(login_response(user, request))


# 로그아웃 (refresh를 블랙리스트에 등록해 더는 재발급에 못 쓰게 함)
# refresh 자체가 본인 확인 수단이라 access는 보지 않음 (만료된 access가 붙어 와도 401 없이 처리)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def logout(request):
    serializer = LogoutSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        RefreshToken(serializer.validated_data["refresh"]).blacklist()
    except TokenError:
        pass  # 이미 만료·블랙리스트된 refresh면 이미 로그아웃된 상태라 그대로 성공 처리

    return Response(status=status.HTTP_204_NO_CONTENT)


# 내 정보 응답 모양
def my_info(user, request):
    data = user_summary(user, request)
    data["bio"] = user.bio or None
    data["household_size"] = user.household_size
    data["preferred_cuisines"] = user.preferred_cuisines
    data["is_public"] = user.is_public
    data["pending_follow_request_cnt"] = get_follow_requests(user).count()
    data["date_joined"] = timezone.localtime(user.date_joined)
    return data


# 내 정보 (GET) · 프로필 수정 (PATCH, 보낸 값만 바꿈), /users/me/
@api_view(["GET", "PATCH"])
def me(request):
    if request.method == "GET":
        return Response(my_info(request.user, request))

    # 1. 입력 검사 (partial=True: 보내지 않은 값은 검사하지 않음)
    user = request.user
    serializer = MeUpdateSerializer(user, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    changes = serializer.validated_data
    is_public = changes.pop("is_public", None)

    # 2. 보낸 값만 저장 (공개 여부는 받은 요청 자동 승인까지 함께 처리)
    auto_accepted_cnt = 0
    try:
        with transaction.atomic():
            for name, value in changes.items():
                setattr(user, name, value)
            user.save(update_fields=list(changes))
            if is_public is not None:
                auto_accepted_cnt = change_visibility(user, is_public)
    except IntegrityError:
        # 검사 통과 후 저장 사이에 다른 사용자가 같은 닉네임을 먼저 쓴 경우
        raise serializers.ValidationError({"nickname": "이미 사용 중인 닉네임이에요."})

    data = my_info(user, request)
    data["auto_accepted_cnt"] = auto_accepted_cnt
    return Response(data)


# 비밀번호 변경 (바꾸면 모든 기기에서 다시 로그인해야 함)
@api_view(["POST"])
def change_password(request):
    user = request.user
    serializer = PasswordChangeSerializer(user, data=request.data)
    serializer.is_valid(raise_exception=True)

    with transaction.atomic():
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        blacklist_all_tokens(user)

    return Response(status=status.HTTP_204_NO_CONTENT)


# 회원 탈퇴 (비밀번호가 있는 계정은 다시 확인한 뒤 진행, 되돌릴 수 없음)
@api_view(["POST"])
def withdraw(request):
    serializer = WithdrawSerializer(request.user, data=request.data)
    serializer.is_valid(raise_exception=True)
    withdraw_user(request.user)
    return Response(status=status.HTTP_204_NO_CONTENT)

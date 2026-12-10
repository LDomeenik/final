from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models.functions import Collate
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Region, User
from .serializers import SignupSerializer


# 시·군·구 목록 (회원가입 지역 선택용)
@api_view(["GET"])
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
    if User.objects.filter(nickname__iexact=nickname).exists():
        return Response({"available": False, "message": "이미 사용 중인 닉네임이에요."})

    return Response({"available": True, "message": "사용할 수 있는 닉네임이에요."})


# 회원가입 (가입 즉시 로그인 상태가 되도록 토큰까지 발급)
@api_view(["POST"])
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
    region = None
    if user.region is not None:
        region = {
            "region_code": user.region.region_code,
            "sido_name": user.region.sido_name,
            "sigungu_name": user.region.sigungu_name,
        }

    user_data = {
        "id": user.id,
        "email": user.email,
        "nickname": user.nickname,
        "profile_image_url": None,
        "region": region,
    }

    return Response(
        {
            "user": user_data,
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        },
        status=status.HTTP_201_CREATED,
    )

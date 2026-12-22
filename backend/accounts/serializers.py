from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Region, User

# 선호 요리: 공공 레시피(COOKRCP01)의 요리 종류와 같은 값
CUISINE_CHOICES = ["밥", "국&찌개", "반찬", "일품", "후식"]


# 활동 지역 응답 모양 (없으면 null)
def region_summary(region):
    if region is None:
        return None
    return {
        "region_code": region.region_code,
        "sido_name": region.sido_name,
        "sigungu_name": region.sigungu_name,
    }


# 회원가입 입력 검증
class SignupSerializer(serializers.Serializer):
    """
    회원가입 요청을 검증합니다.

    - 필수: email, password, password_confirm, nickname
    - 선택: region_code, household_size, preferred_cuisines
    - 통과하면 region_code는 Region 객체로 바뀌어 validated_data에 담김
    """

    # 1. 필드별 기본 규칙
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True)
    nickname = serializers.CharField(min_length=2, max_length=20)
    region_code = serializers.CharField(required=False, allow_null=True)
    household_size = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=10,
    )
    preferred_cuisines = serializers.ListField(
        child=serializers.ChoiceField(choices=CUISINE_CHOICES),
        required=False,
    )

    # 2. 필드 하나씩 추가 검사 (DB 확인이 필요한 것)
    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("이미 사용 중인 이메일이에요.")
        return value

    def validate_nickname(self, value):
        if User.objects.filter(nickname__iexact=value).exists():
            raise serializers.ValidationError("이미 사용 중인 닉네임이에요.")
        return value

    def validate_region_code(self, value):
        if value is None:
            return None

        region = Region.objects.filter(region_code=value, is_active=True).first()

        if region is None:
            raise serializers.ValidationError("지역을 다시 선택해 주세요.")
        return region

    # 3. 여러 필드를 함께 봐야 하는 검사
    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "비밀번호가 일치하지 않아요."})

        # 이메일·닉네임과 비슷한 비밀번호도 막도록 저장 전 사용자 정보를 함께 넘김
        user = User(email=attrs["email"], nickname=attrs["nickname"])
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages})

        return attrs


# 로그인 입력 검증
class LoginSerializer(serializers.Serializer):
    # 형식 오류도 "이메일 또는 비밀번호를 확인해 주세요"로 통일하려고 EmailField 대신 CharField
    email = serializers.CharField()
    password = serializers.CharField(write_only=True)


# 로그아웃 입력 검증
class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


# 내 정보 수정 입력 검증 (PATCH /users/me/, 지금은 공개 여부만)
class MeUpdateSerializer(serializers.Serializer):
    is_public = serializers.BooleanField()

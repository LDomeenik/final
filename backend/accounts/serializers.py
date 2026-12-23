from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from common.uploads import is_own_image

from .email_services import is_email_verified
from .models import Region, User

# 선호 요리: 공공 레시피(COOKRCP01)의 요리 종류와 같은 값
CUISINE_CHOICES = ["밥", "국&찌개", "반찬", "일품", "후식"]

# 탈퇴한 계정의 닉네임 앞부분 (뒤에 #{id}를 붙임, 다른 사용자는 쓸 수 없음)
WITHDRAWN_NICKNAME = "탈퇴한 사용자"


# 활동 지역 응답 모양 (없으면 null)
def region_summary(region):
    if region is None:
        return None
    return {
        "region_code": region.region_code,
        "sido_name": region.sido_name,
        "sigungu_name": region.sigungu_name,
    }


# 닉네임을 쓸 수 없는 이유 (회원가입·중복 확인·프로필 수정 공용)
def get_nickname_error(nickname, user=None):
    """
    - user: 닉네임을 바꾸는 사용자 (지금 쓰는 내 닉네임은 중복으로 보지 않음)
    - 반환: 화면에 보여줄 문구, 쓸 수 있으면 빈 문자열
    """

    if nickname.startswith(WITHDRAWN_NICKNAME):
        return "사용할 수 없는 닉네임이에요."

    users = User.objects.filter(nickname__iexact=nickname)
    if user is not None:
        users = users.exclude(pk=user.pk)
    if users.exists():
        return "이미 사용 중인 닉네임이에요."
    return ""


# 가입할 이메일 (형식과 중복 확인, 회원가입·인증번호 보내기 공용)
class SignupEmailField(serializers.EmailField):
    def to_internal_value(self, data):
        email = super().to_internal_value(data)
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("이미 사용 중인 이메일이에요.")
        return email


# 인증번호 보내기 입력 검증
class EmailCodeSendSerializer(serializers.Serializer):
    email = SignupEmailField(max_length=254)


# 비밀번호를 찾을 수 있는 계정 (이메일로 가입하고 막히지 않은 계정, 없으면 오류)
def get_reset_user(email):
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user is None:
        raise serializers.ValidationError(
            {"email": "이 이메일로 가입한 계정이 없어요. 소셜 로그인으로 가입했는지 확인해 주세요."}
        )
    return user


# 비밀번호 찾기 인증번호 보내기 입력 검증 (AUTH-07)
class PasswordResetCodeSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate(self, attrs):
        get_reset_user(attrs["email"])
        return attrs


# 새 비밀번호 정하기 입력 검증 (AUTH-07)
class PasswordResetSerializer(serializers.Serializer):
    """
    - email_token: 인증번호를 확인하고 받은 토큰
    - 통과하면 비밀번호를 바꿀 사용자가 validated_data의 user에 담김
    """

    email = serializers.EmailField(max_length=254)
    email_token = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if not is_email_verified(attrs["email"], attrs["email_token"]):
            raise serializers.ValidationError({"email": "이메일 인증을 다시 해 주세요."})
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "비밀번호가 일치하지 않아요."}
            )

        attrs["user"] = get_reset_user(attrs["email"])
        try:
            validate_password(attrs["new_password"], user=attrs["user"])
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": error.messages})
        return attrs


# 인증번호 확인 입력 검증
class EmailCodeVerifySerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    code = serializers.RegexField(
        r"^[0-9]{6}$", error_messages={"invalid": "인증번호 6자리를 입력해 주세요."}
    )


# 회원가입 입력 검증
class SignupSerializer(serializers.Serializer):
    """
    회원가입 요청을 검증합니다.

    - 필수: email, email_token, password, password_confirm, nickname
    - email_token: 인증번호를 확인하고 받은 토큰 (이 이메일을 인증했다는 증거)
    - 선택: region_code, household_size, preferred_cuisines
    - 통과하면 region_code는 Region 객체로 바뀌어 validated_data에 담김
    """

    # 1. 필드별 기본 규칙
    email = SignupEmailField(max_length=254)
    email_token = serializers.CharField(write_only=True, required=False, allow_blank=True)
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
    def validate_nickname(self, value):
        error = get_nickname_error(value)
        if error:
            raise serializers.ValidationError(error)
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
        if not is_email_verified(attrs["email"], attrs.get("email_token", "")):
            raise serializers.ValidationError({"email": "이메일 인증을 해 주세요."})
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


# 소셜 로그인 입력 검증 (로그인 화면에서 돌아올 때 받은 값 그대로)
class SocialLoginSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=2000)
    state = serializers.CharField(max_length=200)


# 소셜 가입 입력 검증
class SocialSignupSerializer(serializers.Serializer):
    """
    - signup_token: 소셜 로그인 응답으로 받은 가입 토큰 (10분 동안 유효)
    - 통과하면 region_code는 Region 객체로 바뀌어 validated_data의 region에 담김
    """

    signup_token = serializers.CharField(max_length=2000)
    nickname = serializers.CharField(min_length=2, max_length=20)
    region_code = serializers.PrimaryKeyRelatedField(
        source="region",
        queryset=Region.objects.filter(is_active=True),
        required=False,
        allow_null=True,
        error_messages={"does_not_exist": "지역을 다시 선택해 주세요."},
    )
    household_size = serializers.IntegerField(
        required=False, allow_null=True, min_value=1, max_value=10
    )
    preferred_cuisines = serializers.ListField(
        child=serializers.ChoiceField(choices=CUISINE_CHOICES), required=False
    )

    def validate_nickname(self, value):
        error = get_nickname_error(value)
        if error:
            raise serializers.ValidationError(error)
        return value


# 로그아웃 입력 검증
class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


# 내 정보 수정 입력 검증 (PATCH /users/me/)
class MeUpdateSerializer(serializers.Serializer):
    """
    보낸 값만 검사합니다. MeUpdateSerializer(내 계정, data=..., partial=True)로 사용합니다.

    - profile_image_path: 업로드 API가 준 경로, 빈 문자열이면 사진 삭제
    - region_code, household_size: null이면 비움
    - 통과하면 region_code는 Region 객체로 바뀌어 validated_data의 region에 담김
    """

    nickname = serializers.CharField(min_length=2, max_length=20)
    profile_image_path = serializers.CharField(max_length=300, allow_blank=True)
    bio = serializers.CharField(max_length=100, allow_blank=True)
    region_code = serializers.PrimaryKeyRelatedField(
        source="region",
        queryset=Region.objects.filter(is_active=True),
        allow_null=True,
        error_messages={"does_not_exist": "지역을 다시 선택해 주세요."},
    )
    household_size = serializers.IntegerField(min_value=1, max_value=10, allow_null=True)
    preferred_cuisines = serializers.ListField(
        child=serializers.ChoiceField(choices=CUISINE_CHOICES)
    )
    is_public = serializers.BooleanField()

    def validate_nickname(self, value):
        error = get_nickname_error(value, self.instance)
        if error:
            raise serializers.ValidationError(error)
        return value

    def validate_profile_image_path(self, value):
        if value and not is_own_image(self.instance, value, "profile"):
            raise serializers.ValidationError("사진을 다시 올려 주세요.")
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("바꿀 값을 보내 주세요.")
        return attrs


# 비밀번호 변경 입력 검증 (POST /users/me/password/)
class PasswordChangeSerializer(serializers.Serializer):
    """PasswordChangeSerializer(내 계정, data=...)로 사용합니다."""

    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    new_password_confirm = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        if not self.instance.check_password(value):
            raise serializers.ValidationError("현재 비밀번호가 맞지 않아요.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "비밀번호가 일치하지 않아요."}
            )

        # 회원가입과 같은 규칙 (8자 이상, 흔한 비밀번호·이메일·닉네임과 비슷한 비밀번호 제외)
        try:
            validate_password(attrs["new_password"], user=self.instance)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": error.messages})

        return attrs


# 회원 탈퇴 입력 검증 (POST /users/me/withdraw/)
class WithdrawSerializer(serializers.Serializer):
    """
    WithdrawSerializer(내 계정, data=...)로 사용합니다.
    소셜로 가입해 비밀번호가 없는 계정은 비밀번호를 묻지 않습니다. (화면에서 한 번 더 확인)
    """

    password = serializers.CharField(write_only=True)

    def get_fields(self):
        fields = super().get_fields()
        if not self.instance.has_usable_password():
            del fields["password"]
        return fields

    def validate_password(self, value):
        if not self.instance.check_password(value):
            raise serializers.ValidationError("비밀번호가 맞지 않아요.")
        return value

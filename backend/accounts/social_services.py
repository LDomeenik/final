"""
소셜 로그인과 가입 로직입니다. (AUTH-06)
처음 로그인한 사람은 닉네임을 정해야 가입되므로, 그 사이에는 서명한 가입 토큰으로 본인을 확인합니다.
"""

from django.core import signing
from django.db import IntegrityError, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from common.exceptions import ConflictError

from .models import SocialAccount, User

SIGNUP_SALT = "accounts.social_signup"
SIGNUP_MAX_AGE = 60 * 10  # 가입 토큰을 쓸 수 있는 시간 (10분)


# 이미 가입한 사용자 (처음이면 None, 관리자가 막은 계정이면 403)
def find_social_user(provider, uid):
    account = (
        SocialAccount.objects.select_related("user__region")
        .filter(provider=provider, provider_uid=uid)
        .first()
    )
    if account is None:
        return None
    if not account.user.is_active:
        raise PermissionDenied("사용할 수 없는 계정이에요.")
    return account.user


# 가입 토큰: 어느 서비스의 누구인지를 서버의 비밀키로 서명 (화면이 바꾸면 가입할 수 없음)
def make_signup_token(provider, uid):
    return signing.dumps({"provider": provider, "uid": uid}, salt=SIGNUP_SALT)


def read_signup_token(token):
    try:
        data = signing.loads(token, salt=SIGNUP_SALT, max_age=SIGNUP_MAX_AGE)
    except signing.BadSignature as error:  # 시간이 지난 토큰(SignatureExpired)도 포함
        raise ConflictError("가입 시간이 지났어요. 다시 로그인해 주세요.") from error
    return data["provider"], data["uid"]


# 소셜 계정으로 가입 (이메일 없음, 비밀번호로는 로그인할 수 없음)
def create_social_user(provider, uid, profile):
    """
    - profile: 가입 화면에서 정한 값 (nickname, 선택: region, household_size, preferred_cuisines)

    같은 이메일의 기존 계정과 합치지 않습니다. (같은 사람인지 확인할 수 없음)
    """

    user = User(email=None, **profile)
    user.set_unusable_password()
    try:
        with transaction.atomic():
            user.save()
            SocialAccount.objects.create(user=user, provider=provider, provider_uid=uid)
    except IntegrityError as error:
        # 버튼을 두 번 눌렀거나, 검사한 뒤 저장하기 전에 다른 사용자가 같은 닉네임을 쓴 경우
        if SocialAccount.objects.filter(provider=provider, provider_uid=uid).exists():
            raise ConflictError("이미 가입한 계정이에요. 다시 로그인해 주세요.") from error
        raise ValidationError({"nickname": ["이미 사용 중인 닉네임이에요."]}) from error
    return user

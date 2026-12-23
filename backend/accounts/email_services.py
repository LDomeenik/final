"""
이메일 인증 로직입니다. (AUTH-01 회원가입, AUTH-07 비밀번호 찾기)
메일로 보낸 6자리 번호를 확인하면 인증 토큰을 주고,
가입하거나 비밀번호를 바꿀 때 그 토큰으로 인증한 이메일인지 확인합니다.
"""

import logging
import secrets
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework.exceptions import Throttled, ValidationError

from common.exceptions import ExternalAPIError

from .models import EmailVerification

logger = logging.getLogger(__name__)

CODE_VALID_FOR = timedelta(minutes=5)  # 인증번호를 쓸 수 있는 시간
RESEND_AFTER = timedelta(minutes=1)  # 같은 이메일로 다시 보낼 수 있는 간격
MAX_ATTEMPTS = 5  # 인증번호 하나를 틀릴 수 있는 횟수

TOKEN_SALT = "accounts.email_verified"
TOKEN_MAX_AGE = 60 * 30  # 인증한 뒤 가입·비밀번호 변경을 마칠 수 있는 시간 (30분)


# 저장할 해시 (번호를 그대로 저장하지 않음, 이메일도 섞어서 다른 이메일의 번호로 쓸 수 없음)
def hash_code(email, code):
    return salted_hmac(TOKEN_SALT, f"{email}:{code}").hexdigest()


# 인증번호 보내기 (이메일마다 마지막 번호 하나만 유효)
def send_verification_code(email, purpose):
    """
    - email: 형식과 가입 여부를 확인한 이메일
    - purpose: 메일 문구에 넣을 용도 (예: 회원가입)
    - 1분 안에 다시 요청하면 429, 메일을 보내지 못하면 502 (바로 다시 시도할 수 있음)
    """

    email = email.lower()
    code = f"{secrets.randbelow(10**6):06d}"
    now = timezone.now()

    with transaction.atomic():
        row, created = EmailVerification.objects.select_for_update().get_or_create(
            email=email, defaults={"code_hash": "", "sent_at": now}
        )
        if not created and now < row.sent_at + RESEND_AFTER:
            raise Throttled(detail="인증번호는 1분에 한 번 받을 수 있어요. 잠시 뒤 눌러 주세요.")
        row.code_hash = hash_code(email, code)
        row.sent_at = now
        row.attempt_cnt = 0
        row.save()

    # 메일은 트랜잭션 밖에서 (메일 서버를 기다리는 동안 DB를 잡고 있지 않게)
    minutes = CODE_VALID_FOR.seconds // 60
    try:
        send_mail(
            subject=f"[Dumb Fridge] 인증번호 {code}",
            message=(
                f"{purpose} 인증번호는 {code} 입니다.\n"
                f"{minutes}분 안에 입력해 주세요.\n\n"
                "직접 요청하지 않았다면 이 메일을 무시해 주세요."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )
    except (SMTPException, OSError) as error:  # 접속 실패·시간 초과는 OSError
        logger.warning("인증 메일을 보내지 못함: %s", error)
        row.delete()
        raise ExternalAPIError(
            "인증 메일을 보내지 못했어요. 이메일 주소를 확인하고 다시 시도해 주세요."
        ) from error


# 인증번호 확인 → 인증 토큰 (POST /auth/email/verify-code/)
def verify_code(email, code):
    email = email.lower()
    row = EmailVerification.objects.filter(
        email=email, sent_at__gt=timezone.now() - CODE_VALID_FOR
    ).first()
    if row is None:
        raise ValidationError({"code": ["인증번호가 만료됐어요. 다시 받아 주세요."]})

    # 비교하기 전에 횟수부터 올림 (동시에 여러 번 보내도 5번을 넘지 못함)
    counted = EmailVerification.objects.filter(pk=row.pk, attempt_cnt__lt=MAX_ATTEMPTS).update(
        attempt_cnt=F("attempt_cnt") + 1
    )
    if not counted:
        raise ValidationError({"code": ["여러 번 틀렸어요. 인증번호를 다시 받아 주세요."]})
    if not constant_time_compare(row.code_hash, hash_code(email, code)):
        raise ValidationError({"code": ["인증번호가 맞지 않아요."]})

    row.delete()
    return make_email_token(email)


# 인증 토큰: 인증한 이메일을 서버의 비밀키로 서명 (화면이 이메일을 바꾸면 가입할 수 없음)
def make_email_token(email):
    return signing.dumps(email.lower(), salt=TOKEN_SALT)


# 이 이메일을 인증했는지 (가입하거나 비밀번호를 바꿀 때 확인)
def is_email_verified(email, token):
    try:
        verified_email = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_MAX_AGE)
    except signing.BadSignature:  # 시간이 지난 토큰(SignatureExpired)도 포함
        return False
    return verified_email == email.lower()

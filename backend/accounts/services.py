from functools import partial

from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from community.models import Post, ShareDetail
from community.services import delete_post
from notifications.models import Notification

from .serializers import WITHDRAWN_NICKNAME


# 모든 기기에서 로그아웃 (발급된 refresh를 전부 블랙리스트에 등록)
# 이미 받은 access는 만료될 때까지(최대 30분) 쓸 수 있음
def blacklist_all_tokens(user):
    blacklisted = []
    for token in OutstandingToken.objects.filter(user=user):
        blacklisted.append(BlacklistedToken(token=token))
    BlacklistedToken.objects.bulk_create(blacklisted, ignore_conflicts=True)


# 회원 탈퇴 (POST /users/me/withdraw/, 되돌릴 수 없음)
@transaction.atomic
def withdraw_user(user):
    """
    계정은 지우지 않고 개인정보만 비웁니다. 쓴 글과 댓글은 "탈퇴한 사용자#{id}"로 남습니다.
    중간에 하나라도 실패하면 모두 저장하지 않습니다.
    """

    # 1. 진행 중인 나눔 글 삭제 (완료한 글은 남김)
    shares = Post.objects.filter(author=user, is_deleted=False).filter(
        share_detail__trade_status__in=[
            ShareDetail.TradeStatus.OPEN,
            ShareDetail.TradeStatus.RESERVED,
        ]
    )
    for post in shares:
        delete_post(post)

    # 2. 이 사람이 다른 사용자에게 보낸 알림 삭제 (문구에 예전 닉네임이 들어 있음)
    Notification.objects.filter(actor=user).delete()

    # 3. 모든 기기에서 로그아웃
    blacklist_all_tokens(user)

    # 4. 소셜 계정 연결 끊기 (같은 소셜 계정으로 다시 가입할 수 있게)
    user.social_accounts.all().delete()

    # 5. 개인정보 비우기
    image_path = user.profile_image_path
    user.is_active = False
    user.withdrawn_at = timezone.now()
    user.nickname = f"{WITHDRAWN_NICKNAME}#{user.id}"
    user.email = None
    user.set_unusable_password()
    user.profile_image_path = ""
    user.bio = ""
    user.region = None
    user.household_size = None
    user.preferred_cuisines = []
    user.equipped_badges = None
    user.save()

    # 6. 프로필 사진 파일 삭제 (파일은 되돌릴 수 없어서 DB 저장이 확정된 뒤에)
    if image_path:
        transaction.on_commit(partial(default_storage.delete, image_path), robust=True)

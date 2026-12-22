"""
팔로우(COM-09)와 계정 공개 여부(AUTH-03) 로직입니다.
비공개 계정의 활동을 누가 볼 수 있는지도 여기서 정합니다. (커뮤니티·레시피 공통)
"""

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from notifications.models import Notification
from notifications.services import create_notification

from .models import Follow, User

# 팔로우하지 않은 상태 (행이 없음)
NOT_FOLLOWING = "none"


# 내가 승인받은 팔로우 대상의 사용자 번호 (서브쿼리로 사용)
def get_following_ids(user):
    return Follow.objects.filter(follower=user, status=Follow.Status.ACCEPTED).values(
        "following_id"
    )


# 비공개 계정을 뺀 조회 조건 (목록용)
def visible_author_condition(user):
    """
    - user: 보는 사람 (비회원이면 공개 계정이 쓴 것만)
    - 반환: 공개 계정, 본인, 승인된 팔로우 대상이 쓴 것만 남기는 조건 (author 필드가 있는 모델용)
    """

    if not user.is_authenticated:
        return Q(author__is_public=True)
    return Q(author__is_public=True) | Q(author=user) | Q(author_id__in=get_following_ids(user))


# 이 사용자의 활동을 볼 수 있는지 (한 명 확인용, 위 조건과 같은 기준)
def can_view_user(viewer, owner):
    if owner.is_public or owner == viewer:
        return True
    if not viewer.is_authenticated:
        return False
    return Follow.objects.filter(
        follower=viewer, following=owner, status=Follow.Status.ACCEPTED
    ).exists()


# 팔로우 상태: none / requested / accepted
def get_follow_status(viewer, owner):
    follow = Follow.objects.filter(follower=viewer, following=owner).first()
    if follow is None:
        return NOT_FOLLOWING
    return follow.status


# 승인된 팔로워 (탈퇴한 사용자 제외)
def get_followers(user):
    return Follow.objects.filter(
        following=user, status=Follow.Status.ACCEPTED, follower__is_active=True
    )


# 승인된 팔로잉 (탈퇴한 사용자 제외)
def get_followings(user):
    return Follow.objects.filter(
        follower=user, status=Follow.Status.ACCEPTED, following__is_active=True
    )


# 아직 처리하지 않은 받은 요청 (탈퇴한 사용자 제외)
def get_follow_requests(user):
    return Follow.objects.filter(
        following=user, status=Follow.Status.REQUESTED, follower__is_active=True
    )


# 팔로워·팔로잉 목록을 볼 수 있는 사용자
def get_viewable_user(viewer, user_id):
    """
    - 없거나 탈퇴한 사용자는 404, 승인받지 않은 비공개 계정은 403
    """

    owner = get_object_or_404(User, id=user_id, is_active=True)
    if not can_view_user(viewer, owner):
        raise PermissionDenied("비공개 계정이에요")
    return owner


# 팔로우 또는 팔로우 요청 (POST /users/{user_id}/follow/, 이미 있으면 그대로)
@transaction.atomic
def follow_user(user, user_id):
    """
    - 공개 계정이면 바로 accepted, 비공개 계정이면 requested
    - 반환: (팔로우, 상대)
    """

    if user.id == user_id:
        raise ValidationError("나는 팔로우할 수 없어요.")

    # 상대가 같은 때에 공개 여부를 바꾸면 요청이 승인되지 않고 남을 수 있어 상대 행을 잠금
    target = get_object_or_404(User.objects.select_for_update(), id=user_id, is_active=True)
    status = Follow.Status.REQUESTED
    accepted_at = None
    if target.is_public:
        status = Follow.Status.ACCEPTED
        accepted_at = timezone.now()

    follow, created = Follow.objects.get_or_create(
        follower=user,
        following=target,
        defaults={"status": status, "accepted_at": accepted_at},
    )
    if created and target.is_public:
        create_notification(
            target,
            Notification.NotifType.FOLLOW,
            f"{user.nickname}님이 나를 팔로우해요",
            actor=user,
            target_type="user",
            target_id=user.id,
        )
    elif created:
        create_notification(
            target,
            Notification.NotifType.FOLLOW_REQUEST,
            f"{user.nickname}님이 팔로우를 요청했어요",
            actor=user,
            target_type="follow_request",
            target_id=user.id,
        )
    return follow, target


# 언팔로우 또는 요청 취소 (DELETE /users/{user_id}/follow/, 없으면 그대로)
def unfollow_user(user, user_id):
    target = get_object_or_404(User, id=user_id)
    Follow.objects.filter(follower=user, following=target).delete()
    return target


# 내 팔로워 삭제 (DELETE /users/me/followers/{user_id}/, 없으면 그대로)
def remove_follower(user, follower_id):
    Follow.objects.filter(
        follower_id=follower_id, following=user, status=Follow.Status.ACCEPTED
    ).delete()


# 팔로우 승인 알림 (요청한 사람에게)
def notify_accepted(user, follower):
    create_notification(
        follower,
        Notification.NotifType.FOLLOW_ACCEPTED,
        f"{user.nickname}님이 팔로우 요청을 승인했어요",
        actor=user,
        target_type="user",
        target_id=user.id,
    )


# 받은 요청 승인
@transaction.atomic
def accept_follow_request(user, follower_id):
    # 조건에 맞는 행만 한 번에 바꿔서, 그 사이 취소된 요청은 승인되지 않음
    updated = Follow.objects.filter(
        follower_id=follower_id, following=user, status=Follow.Status.REQUESTED
    ).update(status=Follow.Status.ACCEPTED, accepted_at=timezone.now())
    if updated == 0:
        raise NotFound("이미 처리했거나 취소된 요청이에요.")
    notify_accepted(user, User.objects.get(id=follower_id))


# 받은 요청 거절 (행을 지워서 다시 요청할 수 있음)
def reject_follow_request(user, follower_id):
    deleted, _ = Follow.objects.filter(
        follower_id=follower_id, following=user, status=Follow.Status.REQUESTED
    ).delete()
    if deleted == 0:
        raise NotFound("이미 처리했거나 취소된 요청이에요.")


# 계정 공개 여부 변경 (PATCH /users/me/)
@transaction.atomic
def change_visibility(user, is_public):
    """
    - 공개로 바꾸면 대기 중인 요청을 모두 승인, 비공개로 바꾸면 기존 팔로워는 그대로
    - 반환: 자동 승인한 요청 수
    """

    locked = User.objects.select_for_update().get(pk=user.pk)
    locked.is_public = is_public
    locked.save(update_fields=["is_public"])
    user.is_public = is_public

    if not is_public:
        return 0

    # 승인할 요청을 먼저 잠가서, 그 사이 취소된 요청에는 알림을 보내지 않음
    follows = list(
        Follow.objects.select_for_update(of=("self",))
        .filter(following=user, status=Follow.Status.REQUESTED)
        .select_related("follower")
    )
    for follow in follows:
        follow.status = Follow.Status.ACCEPTED
        follow.accepted_at = timezone.now()
        follow.save(update_fields=["status", "accepted_at"])
        notify_accepted(user, follow.follower)
    return len(follows)

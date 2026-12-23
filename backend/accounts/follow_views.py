"""
사용자 프로필(AUTH-05)과 팔로우(COM-09) API입니다.
저장·권한 확인은 follow_services에 맡기고, 여기서는 요청과 응답만 다룹니다.
"""

from django.db.models import OuterRef, Subquery
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from common.pagination import ApiCursorPagination
from common.uploads import get_image_url
from scores.badge_services import get_equipped_badges
from scores.services import no_score

from .follow_services import (
    NOT_FOLLOWING,
    accept_follow_request,
    can_view_user,
    follow_user,
    get_follow_requests,
    get_follow_status,
    get_followers,
    get_followings,
    get_viewable_user,
    reject_follow_request,
    remove_follower,
    unfollow_user,
)
from .models import Follow, User
from .serializers import region_summary


# 팔로워·팔로잉·받은 요청 목록 (최신순 20명씩)
class FollowPagination(ApiCursorPagination):
    page_size = 20
    ordering = ("-created_at", "-follow_id")


# 목록에 보여 줄 사용자 한 명
def user_row(request, user):
    return {
        "id": user.id,
        "nickname": user.nickname,
        "profile_image_url": get_image_url(user.profile_image_path, request),
    }


# 사용자 프로필 (GET /users/{user_id}/)
@api_view(["GET"])
def user_profile(request, user_id):
    """
    비공개 계정이고 승인된 팔로워가 아니면 점수를 숨기고 can_view를 false로 응답합니다.
    탈퇴한 사용자는 is_withdrawn만 true이고 활동 정보는 비어 있습니다.
    """

    owner = get_object_or_404(User.objects.select_related("region"), id=user_id)
    can_view = owner.is_active and can_view_user(request.user, owner)

    data = user_row(request, owner)
    data["bio"] = owner.bio or None
    data["region"] = region_summary(owner.region)
    data["is_public"] = owner.is_public
    data["is_withdrawn"] = not owner.is_active
    data["can_view"] = can_view
    data["this_week_score"] = no_score(owner, "")["current_score"] if can_view else None
    data["badges"] = get_equipped_badges(owner) if can_view else []
    data["follower_cnt"] = get_followers(owner).count()
    data["following_cnt"] = get_followings(owner).count()
    data["follow_status"] = get_follow_status(request.user, owner)
    data["is_me"] = owner == request.user
    return Response(data)


# 팔로우 (POST) · 언팔로우와 요청 취소 (DELETE), /users/{user_id}/follow/
@api_view(["POST", "DELETE"])
def user_follow(request, user_id):
    """
    같은 요청을 여러 번 보내도 결과가 같고, 처리한 뒤의 현재 상태를 응답합니다.
    """

    if request.method == "POST":
        follow, target = follow_user(request.user, user_id)
        follow_status = follow.status
    else:
        target = unfollow_user(request.user, user_id)
        follow_status = NOT_FOLLOWING

    return Response({"follow_status": follow_status, "follower_cnt": get_followers(target).count()})


# 팔로워·팔로잉 목록 응답
def follow_list_response(request, follows, field):
    """
    - follows: 팔로우 행
    - field: 보여 줄 쪽 (follower / following)
    follow_status는 목록 주인이 아니라 보는 사람이 그 사용자를 팔로우한 상태입니다.
    """

    my_follow = Follow.objects.filter(follower=request.user, following_id=OuterRef(f"{field}_id"))
    follows = follows.select_related(field).annotate(
        my_status=Subquery(my_follow.values("status")[:1])
    )

    paginator = FollowPagination()
    rows = []
    for follow in paginator.paginate_queryset(follows, request):
        user = getattr(follow, field)
        row = user_row(request, user)
        row["follow_status"] = follow.my_status or NOT_FOLLOWING
        row["is_me"] = user == request.user
        rows.append(row)
    return paginator.get_paginated_response(rows)


# 팔로워 목록 (GET /users/{user_id}/followers/)
@api_view(["GET"])
def follower_list(request, user_id):
    owner = get_viewable_user(request.user, user_id)
    return follow_list_response(request, get_followers(owner), "follower")


# 팔로잉 목록 (GET /users/{user_id}/followings/)
@api_view(["GET"])
def following_list(request, user_id):
    owner = get_viewable_user(request.user, user_id)
    return follow_list_response(request, get_followings(owner), "following")


# 내 팔로워 삭제 (DELETE /users/me/followers/{user_id}/)
@api_view(["DELETE"])
def my_follower(request, user_id):
    remove_follower(request.user, user_id)
    return Response(status=status.HTTP_204_NO_CONTENT)


# 받은 팔로우 요청 목록 (GET /users/me/follow-requests/)
@api_view(["GET"])
def follow_request_list(request):
    paginator = FollowPagination()
    follows = get_follow_requests(request.user).select_related("follower")
    rows = []
    for follow in paginator.paginate_queryset(follows, request):
        row = user_row(request, follow.follower)
        row["requested_at"] = follow.created_at
        rows.append(row)
    return paginator.get_paginated_response(rows)


# 받은 요청 승인 (POST /users/me/follow-requests/{user_id}/accept/)
@api_view(["POST"])
def follow_request_accept(request, user_id):
    accept_follow_request(request.user, user_id)
    return Response({"follower_cnt": get_followers(request.user).count()})


# 받은 요청 거절 (POST /users/me/follow-requests/{user_id}/reject/)
@api_view(["POST"])
def follow_request_reject(request, user_id):
    reject_follow_request(request.user, user_id)
    return Response(status=status.HTTP_204_NO_CONTENT)

"""
레시피를 앱 안의 사람에게 보내는 로직입니다. (REC-09)
보내면 받는 사람에게 알림이 가고, 알림을 누르면 레시피가 열립니다.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from accounts.follow_services import can_view_user, get_followers
from accounts.models import User
from notifications.models import Notification
from notifications.services import create_notification

from .models import Recipe
from .services import check_recipe_visible


# 공유할 수 있는 레시피 (없거나 삭제됐으면 404, 볼 수 없는 비공개 계정의 레시피는 403)
def get_sharable_recipe(user, recipe_id):
    recipes = Recipe.objects.defer("embedding", "raw_payload").select_related("author")
    recipe = get_object_or_404(recipes, recipe_id=recipe_id, is_active=True)
    check_recipe_visible(user, recipe)
    return recipe


# 레시피를 받을 수 있는 사람 (나를 팔로우하는 사람, 닉네임순)
def get_share_targets(user, recipe):
    """
    팔로워에게만 보낼 수 있게 해서, 모르는 사람에게 알림을 계속 보내는 일을 막습니다.
    비공개 계정의 레시피는 그 레시피를 볼 수 있는 사람만 남깁니다.

    - 반환: [User, ...] is_sent(이 레시피를 이미 보냈는지)가 붙어 있음
    """

    follower_ids = get_followers(user).values("follower_id")
    targets = list(User.objects.filter(id__in=follower_ids).order_by("nickname"))
    if recipe.author is not None and not recipe.author.is_public:
        targets = [target for target in targets if can_view_user(target, recipe.author)]

    sent_ids = set(
        Notification.objects.filter(
            notif_type=Notification.NotifType.RECIPE_SHARED,
            actor=user,
            target_id=recipe.recipe_id,
        ).values_list("recipient_id", flat=True)
    )
    for target in targets:
        target.is_sent = target.id in sent_ids
    return targets


# 레시피 보내기 (같은 사람에게 같은 레시피는 한 번만)
@transaction.atomic
def share_recipe(user, recipe, user_ids):
    """
    - user_ids: 받는 사람 번호 목록
    - 반환: 이번에 새로 보낸 사람 수 (이미 보낸 사람은 세지 않음)
    - 받을 수 없는 사람이 섞여 있으면 아무에게도 보내지 않음 (400)
    """

    targets = {target.id: target for target in get_share_targets(user, recipe)}
    if not set(user_ids) <= set(targets):
        raise ValidationError({"user_ids": ["나를 팔로우하는 사람에게만 보낼 수 있어요."]})

    sent_cnt = 0
    for user_id in set(user_ids):
        target = targets[user_id]
        if target.is_sent:
            continue
        create_notification(
            target,
            Notification.NotifType.RECIPE_SHARED,
            f"{user.nickname}님이 '{recipe.recipe_name}' 레시피를 공유했어요",
            actor=user,
            target_type="recipe",
            target_id=recipe.recipe_id,
        )
        sent_cnt += 1
    return sent_cnt

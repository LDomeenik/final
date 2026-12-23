"""
알림 목록의 응답 모양입니다.
"""

from rest_framework import serializers

from community.models import Post
from community.serializers import AuthorSerializer
from recipes.models import Recipe

from .models import Notification


# 이 페이지의 알림이 가리키는 글 중 삭제되지 않은 글 번호 (글마다 확인하지 않고 한 번에)
def get_existing_post_ids(notifications):
    post_ids = []
    for notification in notifications:
        if notification.target_type == "post":
            post_ids.append(notification.target_id)
    posts = Post.objects.filter(post_id__in=post_ids, is_deleted=False)
    return set(posts.values_list("post_id", flat=True))


# 이 페이지의 알림이 가리키는 레시피 중 삭제되지 않은 레시피 번호
def get_existing_recipe_ids(notifications):
    recipe_ids = []
    for notification in notifications:
        if notification.target_type == "recipe":
            recipe_ids.append(notification.target_id)
    recipes = Recipe.objects.filter(recipe_id__in=recipe_ids, is_active=True)
    return set(recipes.values_list("recipe_id", flat=True))


# 알림 한 줄
class NotificationSerializer(serializers.ModelSerializer):
    """
    context["existing_post_ids"]: get_existing_post_ids의 결과
    context["existing_recipe_ids"]: get_existing_recipe_ids의 결과
    """

    actor = AuthorSerializer(read_only=True)
    target = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "notification_id",
            "notif_type",
            "message",
            "actor",
            "target",
            "is_read",
            "created_at",
        ]

    # 이동 대상 (exists가 false면 화면에서 "삭제된 콘텐츠예요" 안내)
    def get_target(self, notification):
        exists = True
        if notification.target_type == "post":
            exists = notification.target_id in self.context["existing_post_ids"]
        elif notification.target_type == "recipe":
            exists = notification.target_id in self.context["existing_recipe_ids"]
        return {
            "type": notification.target_type,
            "id": notification.target_id,
            "exists": exists,
        }

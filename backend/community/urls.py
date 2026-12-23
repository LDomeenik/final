"""
커뮤니티 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("posts/feed/", views.feed_list, name="feed_list"),
    path(
        "posts/feed/completions/", views.linkable_completion_list, name="linkable_completion_list"
    ),
    path("posts/feed/brag/", views.brag_create, name="brag_create"),
    path("posts/feed/recipe/", views.recipe_post_create, name="recipe_post_create"),
    path("posts/share/", views.share_list, name="share_list"),
    path("users/<int:user_id>/posts/", views.user_post_list, name="user_post_list"),
    path("posts/<int:post_id>/", views.post_detail, name="post_detail"),
    path("posts/<int:post_id>/trade-status/", views.trade_status, name="trade_status"),
    path("posts/<int:post_id>/reaction/", views.post_reaction, name="post_reaction"),
    path("posts/<int:post_id>/comments/", views.comment_list, name="comment_list"),
    path("comments/<int:comment_id>/", views.comment_detail, name="comment_detail"),
]

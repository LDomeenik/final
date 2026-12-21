"""
커뮤니티 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("posts/feed/", views.feed_list, name="feed_list"),
    path("posts/<int:post_id>/", views.post_detail, name="post_detail"),
]

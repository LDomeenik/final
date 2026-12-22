from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import follow_views, views

urlpatterns = [
    path("regions/", views.region_list, name="region_list"),
    path("auth/check-email/", views.check_email, name="check_email"),
    path("auth/check-nickname/", views.check_nickname, name="check_nickname"),
    path("auth/signup/", views.signup, name="signup"),
    path("auth/login/", views.login, name="login"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout/", views.logout, name="logout"),
    path("users/me/", views.me, name="me"),
    path("users/me/password/", views.change_password, name="change_password"),
    path("users/me/withdraw/", views.withdraw, name="withdraw"),
    # 프로필·팔로우 (AUTH-05, COM-09)
    path("users/<int:user_id>/", follow_views.user_profile, name="user_profile"),
    path("users/<int:user_id>/follow/", follow_views.user_follow, name="user_follow"),
    path("users/<int:user_id>/followers/", follow_views.follower_list, name="follower_list"),
    path("users/<int:user_id>/followings/", follow_views.following_list, name="following_list"),
    path("users/me/followers/<int:user_id>/", follow_views.my_follower, name="my_follower"),
    path("users/me/follow-requests/", follow_views.follow_request_list, name="follow_request_list"),
    path(
        "users/me/follow-requests/<int:user_id>/accept/",
        follow_views.follow_request_accept,
        name="follow_request_accept",
    ),
    path(
        "users/me/follow-requests/<int:user_id>/reject/",
        follow_views.follow_request_reject,
        name="follow_request_reject",
    ),
]

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import email_views, follow_views, social_views, views

urlpatterns = [
    path("regions/", views.region_list, name="region_list"),
    path("auth/check-email/", views.check_email, name="check_email"),
    path("auth/check-nickname/", views.check_nickname, name="check_nickname"),
    path("auth/email/send-code/", email_views.send_code, name="email_send_code"),
    path(
        "auth/password-reset/send-code/",
        email_views.send_reset_code,
        name="password_reset_send_code",
    ),
    path("auth/password-reset/", email_views.reset_password, name="password_reset"),
    path("auth/email/verify-code/", email_views.verify, name="email_verify_code"),
    path("auth/signup/", views.signup, name="signup"),
    path("auth/login/", views.login, name="login"),
    # 소셜 로그인 (AUTH-06, signup이 {provider}보다 먼저 와야 함)
    path("auth/social/", social_views.social_provider_list, name="social_provider_list"),
    path("auth/social/signup/", social_views.social_signup, name="social_signup"),
    path("auth/social/<str:provider>/", social_views.social_login, name="social_login"),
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

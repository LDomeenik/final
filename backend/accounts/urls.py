from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("regions/", views.region_list, name="region_list"),
    path("auth/check-email/", views.check_email, name="check_email"),
    path("auth/check-nickname/", views.check_nickname, name="check_nickname"),
    path("auth/signup/", views.signup, name="signup"),
    path("auth/login/", views.login, name="login"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout/", views.logout, name="logout"),
    path("users/me/", views.me, name="me"),
]

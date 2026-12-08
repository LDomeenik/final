from django.urls import path

from . import views

urlpatterns = [
    path("regions/", views.region_list, name="region_list"),
    path("auth/check-email/", views.check_email, name="check_email"),
    path("auth/check-nickname/", views.check_nickname, name="check_nickname"),
    path("auth/signup/", views.signup, name="signup"),
]

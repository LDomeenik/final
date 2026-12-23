"""
캡처 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("captures/", views.capture_create, name="capture_create"),
    path("captures/<int:capture_id>/", views.capture_detail, name="capture_detail"),
    path("captures/<int:capture_id>/retry/", views.capture_retry, name="capture_retry"),
    path("captures/<int:capture_id>/confirm/", views.capture_confirm, name="capture_confirm"),
    path("captures/<int:capture_id>/add-items/", views.capture_add_items, name="capture_add_items"),
]

"""
재료 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("ingredients/", views.ingredient_list, name="ingredient_list"),
]
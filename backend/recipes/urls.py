"""
레시피 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("recipes/", views.recipe_list, name="recipe_list"),
    path("recipes/<int:recipe_id>/", views.recipe_detail, name="recipe_detail"),
]

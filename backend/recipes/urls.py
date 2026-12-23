"""
레시피 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import completion_views, recommendation_views, views

urlpatterns = [
    path("recipes/", views.recipe_list, name="recipe_list"),
    path("recipes/<int:recipe_id>/", views.recipe_detail, name="recipe_detail"),
    path("recipes/<int:recipe_id>/like/", views.recipe_like, name="recipe_like"),
    # 요리 완료 (REC-05)
    path(
        "recipes/<int:recipe_id>/completion-preview/",
        completion_views.completion_preview,
        name="completion_preview",
    ),
    path(
        "recipe-completions/",
        completion_views.recipe_completion_create,
        name="recipe_completion_create",
    ),
    # 추천 (REC-01)
    path(
        "recommendations/",
        recommendation_views.recommendation_create,
        name="recommendation_create",
    ),
    path(
        "recommendations/impressions/<int:impression_id>/click/",
        recommendation_views.impression_click,
        name="impression_click",
    ),
]

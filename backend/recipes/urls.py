"""
레시피 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import (
    completion_cancel_views,
    completion_views,
    recommendation_views,
    share_views,
    views,
)

urlpatterns = [
    path("recipes/", views.recipe_list, name="recipe_list"),
    path("recipes/<int:recipe_id>/", views.recipe_detail, name="recipe_detail"),
    path("recipes/<int:recipe_id>/like/", views.recipe_like, name="recipe_like"),
    path("recipes/<int:recipe_id>/share/", share_views.recipe_share, name="recipe_share"),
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
    # 요리 완료 취소 (INV-07)
    path(
        "recipe-completions/recent/",
        completion_cancel_views.cancellable_completion_list,
        name="cancellable_completion_list",
    ),
    path(
        "recipe-completions/<int:completion_id>/revert/",
        completion_cancel_views.recipe_completion_revert,
        name="recipe_completion_revert",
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

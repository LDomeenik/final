from django.urls import path

from . import views

urlpatterns = [
    path("rankings/region/", views.region_ranking, name="region_ranking"),
    path("badges/", views.badge_list, name="badge_list"),
    path("badges/equipped/", views.badge_equip, name="badge_equip"),
    # 점수 게이지·점수 내역 (SCR-02)
    path("scores/weekly/", views.weekly_score, name="weekly_score"),
    path("users/me/score-events/", views.score_event_list, name="score_event_list"),
]

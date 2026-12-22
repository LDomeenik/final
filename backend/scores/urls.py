from django.urls import path

from . import views

urlpatterns = [
    path("rankings/region/", views.region_ranking, name="region_ranking"),
    path("badges/", views.badge_list, name="badge_list"),
]

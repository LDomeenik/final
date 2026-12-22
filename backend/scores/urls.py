from django.urls import path

from . import views

urlpatterns = [
    path("rankings/region/", views.region_ranking, name="region_ranking"),
]

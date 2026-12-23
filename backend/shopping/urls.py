from django.urls import path

from . import views

urlpatterns = [
    path("shopping-memos/", views.shopping_memo_list, name="shopping_memo_list"),
    path("shopping-memos/<int:memo_id>/", views.shopping_memo_detail, name="shopping_memo_detail"),
]

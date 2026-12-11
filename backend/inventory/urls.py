"""
재고 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("inventory-items/", views.inventory_item_list, name="inventory_item_list"),
    path(
        "inventory-items/<int:item_id>/", views.inventory_item_detail, name="inventory_item_detail"
    ),
    path(
        "inventory-items/<int:item_id>/move/", views.inventory_item_move, name="inventory_item_move"
    ),
    path(
        "inventory-items/<int:item_id>/use-up/",
        views.inventory_item_use_up,
        name="inventory_item_use_up",
    ),
    path(
        "inventory-items/<int:item_id>/discard/",
        views.inventory_item_discard,
        name="inventory_item_discard",
    ),
]

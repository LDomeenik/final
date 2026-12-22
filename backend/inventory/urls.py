"""
재고 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("inventory-items/", views.inventory_item_list, name="inventory_item_list"),
    path(
        "inventory-items/turn-off/", views.inventory_item_turn_off, name="inventory_item_turn_off"
    ),
    path(
        "inventory-items/use-oldest/",
        views.inventory_item_use_oldest,
        name="inventory_item_use_oldest",
    ),
    path(
        "inventory-items/set-frozen/",
        views.inventory_item_set_frozen,
        name="inventory_item_set_frozen",
    ),
    path("inventory-events/revert/", views.inventory_event_revert, name="inventory_event_revert"),
]

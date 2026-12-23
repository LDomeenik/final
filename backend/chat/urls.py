"""
채팅 API 주소입니다. config/urls.py에서 api/v1/ 아래에 연결합니다.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("posts/<int:post_id>/chat/", views.chat_open, name="chat_open"),
    path("chats/", views.chat_list, name="chat_list"),
    path("chats/<int:room_id>/", views.chat_detail, name="chat_detail"),
    path("chats/<int:room_id>/messages/", views.message_list, name="chat_message_list"),
    path("chats/<int:room_id>/read/", views.chat_read, name="chat_read"),
    path("chats/<int:room_id>/block/", views.chat_block, name="chat_block"),
    path("chats/<int:room_id>/report/", views.chat_report, name="chat_report"),
    path("chat-messages/<int:message_id>/", views.message_detail, name="chat_message_detail"),
]

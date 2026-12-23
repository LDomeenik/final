"""
알림 API입니다. (NOTI-02)
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from common.pagination import ApiCursorPagination

from .models import Notification
from .serializers import (
    NotificationSerializer,
    get_existing_post_ids,
    get_existing_recipe_ids,
)
from .services import get_notifications, hide_notifications, mark_as_read


# 최신순 20개씩
class NotificationPagination(ApiCursorPagination):
    page_size = 20
    ordering = ("-created_at", "-notification_id")


# 안 읽은 알림 수 (GET /notifications/unread-count/, 화면이 30초마다 부름)
@api_view(["GET"])
def unread_count(request):
    count = get_notifications(request.user).filter(is_read=False).count()
    return Response({"unread_count": count})


# 알림 목록 (GET /notifications/, 최근 30일) / 전체 삭제 (DELETE)
@api_view(["GET", "DELETE"])
def notification_list(request):
    if request.method == "DELETE":
        hide_notifications(get_notifications(request.user))
        return Response(status=status.HTTP_204_NO_CONTENT)

    paginator = NotificationPagination()
    notifications = get_notifications(request.user).select_related("actor")
    page = paginator.paginate_queryset(notifications, request)

    context = {
        "request": request,
        "existing_post_ids": get_existing_post_ids(page),
        "existing_recipe_ids": get_existing_recipe_ids(page),
    }
    serializer = NotificationSerializer(page, many=True, context=context)
    return paginator.get_paginated_response(serializer.data)


# 알림 하나 삭제 (DELETE /notifications/{notification_id}/, 남의 알림과 이미 지운 알림은 404)
@api_view(["DELETE"])
def notification_detail(request, notification_id):
    notification = get_object_or_404(
        Notification, notification_id=notification_id, recipient=request.user, is_deleted=False
    )
    hide_notifications(Notification.objects.filter(pk=notification.pk))
    return Response(status=status.HTTP_204_NO_CONTENT)


# 알림 하나 읽음 (POST /notifications/{notification_id}/read/, 남의 알림은 404)
@api_view(["POST"])
def notification_read(request, notification_id):
    notification = get_object_or_404(
        Notification, notification_id=notification_id, recipient=request.user
    )
    mark_as_read(Notification.objects.filter(pk=notification.pk))
    return Response(status=status.HTTP_204_NO_CONTENT)


# 모두 읽음 (POST /notifications/read-all/)
@api_view(["POST"])
def notification_read_all(request):
    mark_as_read(Notification.objects.filter(recipient=request.user))
    return Response(status=status.HTTP_204_NO_CONTENT)

"""API URL patterns for /api/notifications/."""

from django.urls import path

from . import api_views

app_name = "notifications_api"

urlpatterns = [
    path("", api_views.NotificationListAPIView.as_view(), name="api_list"),
    path("read-all/", api_views.NotificationMarkAllReadAPIView.as_view(), name="api_mark_all_read"),
    path("<str:notification_id>/read/", api_views.NotificationMarkReadAPIView.as_view(), name="api_mark_read"),
]

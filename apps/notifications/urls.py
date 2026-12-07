"""Web URL patterns for In-App Notifications."""

from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("notifications/", views.notification_inbox_view, name="inbox"),
    path("notifications/read-all/", views.mark_all_notifications_read_view, name="mark_all_read"),
    path("notifications/<str:notification_id>/read/", views.mark_notification_read_view, name="mark_read"),
]

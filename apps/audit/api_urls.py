"""API URL patterns for /api/audit/."""

from django.urls import path

from . import api_views

app_name = "audit_api"

urlpatterns = [
    path("events/", api_views.AdminAuditLogListAPIView.as_view(), name="api_events"),
]

"""Web URL patterns for Admin-only Platform Audit Logs."""

from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("admin-panel/audit-logs/", views.admin_audit_logs_view, name="admin_logs"),
]

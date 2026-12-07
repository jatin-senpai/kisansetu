"""Web URL routes for authentication, dashboard redirect, and Admin portal."""

from django.urls import path

from . import admin_views, views

app_name = "accounts"

urlpatterns = [
    path("auth/login/", views.login_view, name="login"),
    path("auth/register/", views.register_view, name="register"),
    path("auth/logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard_redirect_view, name="dashboard_redirect"),
    path("admin-portal/dashboard/", views.admin_dashboard_view, name="admin_dashboard"),
    path("admin-portal/users/", admin_views.admin_users_view, name="admin_users"),
    path("admin-portal/verifications/", admin_views.admin_verifications_view, name="admin_verifications"),
    path("admin-portal/listings/", admin_views.admin_listings_moderation_view, name="admin_listings"),
    path("admin-portal/orders/", admin_views.admin_orders_disputes_view, name="admin_orders"),
]

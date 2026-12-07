"""DRF API URL routes for authentication and admin management."""

from django.urls import path

from . import admin_api_views, api_views

app_name = "accounts_api"

urlpatterns = [
    path("register/", api_views.RegisterAPIView.as_view(), name="register"),
    path("login/", api_views.LoginAPIView.as_view(), name="login"),
    path("session/", api_views.SessionExchangeAPIView.as_view(), name="session"),
    path("logout/", api_views.LogoutAPIView.as_view(), name="logout"),
    path("me/", api_views.MeAPIView.as_view(), name="me"),
    path("health/", api_views.FirebaseHealthAPIView.as_view(), name="health"),
    # Admin management APIs
    path("admin/users/", admin_api_views.AdminUsersAPIView.as_view(), name="admin_users"),
    path("admin/users/<str:uid>/status/", admin_api_views.AdminUserStatusAPIView.as_view(), name="admin_user_status"),
    path("admin/verifications/", admin_api_views.AdminVerificationsAPIView.as_view(), name="admin_verifications"),
    path(
        "admin/verifications/<str:verification_id>/review/",
        admin_api_views.AdminReviewVerificationAPIView.as_view(),
        name="admin_review_verification",
    ),
    path(
        "admin/listings/<str:listing_id>/moderate/",
        admin_api_views.AdminModerateListingAPIView.as_view(),
        name="admin_moderate_listing",
    ),
    path(
        "admin/orders/<str:order_id>/dispute/",
        admin_api_views.AdminOrderDisputeAPIView.as_view(),
        name="admin_order_dispute",
    ),
]

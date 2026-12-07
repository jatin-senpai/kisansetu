"""Web URL routes for Farmer, Buyer, and Transporter dashboards & profiles."""

from django.urls import path

from . import views

app_name = "profiles"

urlpatterns = [
    path("farmer/dashboard/", views.farmer_dashboard_view, name="farmer_dashboard"),
    path("farmer/profile/", views.farmer_profile_view, name="farmer_profile"),
    path("buyer/dashboard/", views.buyer_dashboard_view, name="buyer_dashboard"),
    path("buyer/profile/", views.buyer_profile_view, name="buyer_profile"),
    path("transporter/dashboard/", views.transporter_dashboard_view, name="transporter_dashboard"),
    path("transporter/profile/", views.transporter_profile_view, name="transporter_profile"),
]

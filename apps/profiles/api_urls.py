"""DRF API URL routes for role-specific profiles."""

from django.urls import path

from . import api_views

app_name = "profiles_api"

urlpatterns = [
    path("farmer/<str:uid>/", api_views.FarmerProfileAPIView.as_view(), name="farmer_profile"),
    path("buyer/<str:uid>/", api_views.BuyerProfileAPIView.as_view(), name="buyer_profile"),
    path("transporter/<str:uid>/", api_views.TransporterProfileAPIView.as_view(), name="transporter_profile"),
]

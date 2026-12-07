"""DRF API URL routes for Buyer Discovery."""

from django.urls import path

from . import discovery_api_views

app_name = "marketplace_api"

urlpatterns = [
    path("listings/", discovery_api_views.MarketplaceListingSearchAPIView.as_view(), name="listing_search"),
    path(
        "listings/<str:listing_id>/",
        discovery_api_views.MarketplaceListingDetailAPIView.as_view(),
        name="listing_detail",
    ),
]

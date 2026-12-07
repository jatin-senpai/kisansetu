"""DRF API URL routes for Listings."""

from django.urls import path

from . import api_views

app_name = "listings_api"

urlpatterns = [
    path("", api_views.ListingListCreateAPIView.as_view(), name="listing_list"),
    path("<str:listing_id>/", api_views.ListingDetailAPIView.as_view(), name="listing_detail"),
    path("<str:listing_id>/pause/", api_views.ListingPauseAPIView.as_view(), name="listing_pause"),
    path("<str:listing_id>/activate/", api_views.ListingActivateAPIView.as_view(), name="listing_activate"),
    path("<str:listing_id>/close/", api_views.ListingCloseAPIView.as_view(), name="listing_close"),
]

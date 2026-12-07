"""Web URL routes for Farmer and FPO Listing Management."""

from django.urls import path

from . import discovery_views, views

app_name = "listings"

urlpatterns = [
    # Buyer discovery routes
    path("buyer/browse/", discovery_views.buyer_browse_listings_view, name="buyer_browse"),
    path("buyer/listings/<str:listing_id>/", discovery_views.buyer_listing_detail_view, name="buyer_listing_detail"),
    # Farmer routes
    path("farmer/farms/create/", views.farmer_create_farm_view, name="farmer_create_farm"),
    path("farmer/listings/", views.farmer_listings_view, name="farmer_listings"),
    path("farmer/listings/create/", views.farmer_create_listing_view, name="farmer_create_listing"),
    path("farmer/listings/<str:listing_id>/", views.farmer_listing_detail_view, name="farmer_listing_detail"),
    path("farmer/listings/<str:listing_id>/edit/", views.farmer_edit_listing_view, name="farmer_edit_listing"),
    path(
        "farmer/listings/<str:listing_id>/pause/",
        views.farmer_listing_transition_view,
        {"action": "pause"},
        name="farmer_pause_listing",
    ),
    path(
        "farmer/listings/<str:listing_id>/activate/",
        views.farmer_listing_transition_view,
        {"action": "activate"},
        name="farmer_activate_listing",
    ),
    path(
        "farmer/listings/<str:listing_id>/close/",
        views.farmer_listing_transition_view,
        {"action": "close"},
        name="farmer_close_listing",
    ),
    # FPO operator routes
    path("fpo/members/", views.fpo_members_view, name="fpo_members"),
    path("fpo/listings/", views.fpo_listings_view, name="fpo_listings"),
    path("fpo/listings/create/", views.fpo_create_listing_view, name="fpo_create_listing"),
    path("fpo/listings/<str:listing_id>/", views.fpo_listing_detail_view, name="fpo_listing_detail"),
    path("fpo/listings/<str:listing_id>/edit/", views.fpo_edit_listing_view, name="fpo_edit_listing"),
    path(
        "fpo/listings/<str:listing_id>/pause/",
        views.fpo_listing_transition_view,
        {"action": "pause"},
        name="fpo_pause_listing",
    ),
    path(
        "fpo/listings/<str:listing_id>/activate/",
        views.fpo_listing_transition_view,
        {"action": "activate"},
        name="fpo_activate_listing",
    ),
    path(
        "fpo/listings/<str:listing_id>/close/",
        views.fpo_listing_transition_view,
        {"action": "close"},
        name="fpo_close_listing",
    ),
]

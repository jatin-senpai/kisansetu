"""Web URL routes for Offers, Counteroffers, and Side-by-Side Comparison."""

from django.urls import path

from . import views

app_name = "offers"

urlpatterns = [
    # Buyer routes
    path("buyer/listings/<str:listing_id>/offer/", views.buyer_create_offer_view, name="buyer_create_offer"),
    path("buyer/offers/", views.buyer_offers_list_view, name="buyer_offers"),
    path("buyer/offers/<str:offer_id>/", views.buyer_offer_detail_view, name="buyer_offer_detail"),
    path("buyer/offers/<str:offer_id>/counter/", views.buyer_counter_offer_view, name="buyer_counter_offer"),
    path("buyer/offers/<str:offer_id>/withdraw/", views.buyer_withdraw_offer_view, name="buyer_withdraw_offer"),
    # Farmer routes
    path("farmer/offers/", views.farmer_offers_list_view, name="farmer_offers"),
    path("farmer/offers/<str:offer_id>/", views.farmer_offer_detail_view, name="farmer_offer_detail"),
    path("farmer/offers/<str:offer_id>/counter/", views.farmer_counter_offer_view, name="farmer_counter_offer"),
    path("farmer/offers/<str:offer_id>/reject/", views.farmer_reject_offer_view, name="farmer_reject_offer"),
    path("farmer/listings/<str:listing_id>/compare/", views.farmer_compare_offers_view, name="farmer_compare_offers"),
    # FPO routes
    path("fpo/offers/", views.fpo_offers_list_view, name="fpo_offers"),
    path("fpo/offers/<str:offer_id>/", views.fpo_offer_detail_view, name="fpo_offer_detail"),
    path("fpo/offers/<str:offer_id>/counter/", views.fpo_counter_offer_view, name="fpo_counter_offer"),
    path("fpo/offers/<str:offer_id>/reject/", views.fpo_reject_offer_view, name="fpo_reject_offer"),
    path("fpo/listings/<str:listing_id>/compare/", views.fpo_compare_offers_view, name="fpo_compare_offers"),
]

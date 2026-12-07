"""DRF API URL routes for Offers & Offer Comparison."""

from django.urls import path

from apps.orders.api_views import OfferAcceptAPIView

from . import api_views

app_name = "offers_api"

urlpatterns = [
    path("", api_views.OfferListCreateAPIView.as_view(), name="offer_list"),
    path("compare/<str:listing_id>/", api_views.ListingOfferCompareAPIView.as_view(), name="offer_compare"),
    path("<str:offer_id>/", api_views.OfferDetailAPIView.as_view(), name="offer_detail"),
    path("<str:offer_id>/accept/", OfferAcceptAPIView.as_view(), name="offer_accept"),
    path("<str:offer_id>/counter/", api_views.OfferCounterAPIView.as_view(), name="offer_counter"),
    path("<str:offer_id>/reject/", api_views.OfferRejectAPIView.as_view(), name="offer_reject"),
    path("<str:offer_id>/withdraw/", api_views.OfferWithdrawAPIView.as_view(), name="offer_withdraw"),
]

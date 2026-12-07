"""DRF API URL routes for Mandis, Price Sources, and Market Prices."""

from django.urls import path

from . import api_views

app_name = "market_prices_api"

urlpatterns = [
    path("mandis/", api_views.MandiListCreateAPIView.as_view(), name="mandi_list"),
    path("price-sources/", api_views.PriceSourceListCreateAPIView.as_view(), name="price_source_list"),
    path("mandi-prices/", api_views.MarketPriceListCreateAPIView.as_view(), name="market_price_list"),
]

"""Web URL routes for Public Mandi Prices & Admin Mandi Management."""

from django.urls import path

from . import views

app_name = "market_prices"

urlpatterns = [
    path("mandi-prices/", views.public_mandi_prices_view, name="public_mandi_prices"),
    path("admin-portal/mandi-prices/", views.admin_mandi_prices_view, name="admin_mandi_prices"),
    path("admin-portal/mandi-prices/seed/", views.admin_seed_mandis_view, name="admin_seed_mandis"),
    path("admin-portal/mandi-prices/sync/", views.admin_sync_agmarknet_view, name="admin_sync_agmarknet"),
]

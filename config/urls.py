"""Root URL routing for KisanSetu Modular Monolith."""

from django.urls import include, path

urlpatterns = [
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.profiles.urls")),
    path("", include("apps.organisations.urls")),
    path("", include("apps.crops.urls")),
    path("", include("apps.listings.urls")),
    path("", include("apps.offers.urls")),
    path("", include("apps.orders.urls")),
    path("", include("apps.market_prices.urls")),
    path("", include("apps.logistics.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.audit.urls")),
    path("api/auth/", include("apps.accounts.api_urls")),
    path("api/profiles/", include("apps.profiles.api_urls")),
    path("api/organisations/", include("apps.organisations.api_urls")),
    path("api/", include("apps.crops.api_urls")),
    path("api/", include("apps.market_prices.api_urls")),
    path("api/listings/", include("apps.listings.api_urls")),
    path("api/marketplace/", include("apps.listings.discovery_api_urls")),
    path("api/offers/", include("apps.offers.api_urls")),
    path("api/orders/", include("apps.orders.api_urls")),
    path("api/logistics/", include("apps.logistics.api_urls")),
    path("api/notifications/", include("apps.notifications.api_urls")),
    path("api/audit/", include("apps.audit.api_urls")),
]

"""URL routes for KisanSetu public informational pages (Milestone 1)."""

from django.urls import path

from apps.market_prices.views import public_mandi_prices_view

from . import views

app_name = "core"

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("about/", views.about_view, name="about"),
    path("how-it-works/", views.how_it_works_view, name="how_it_works"),
    path("browse/", views.browse_crops_preview_view, name="browse_crops"),
    path("mandi-prices/", public_mandi_prices_view, name="mandi_prices"),
    path("contact/", views.contact_view, name="contact"),
    path("health/", views.health_check_view, name="health"),
]

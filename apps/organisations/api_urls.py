"""DRF API URL routes for FPO organisations."""

from django.urls import path

from . import api_views

app_name = "organisations_api"

urlpatterns = [
    path("fpo/<str:uid>/", api_views.FPOOrganisationAPIView.as_view(), name="fpo_profile"),
]

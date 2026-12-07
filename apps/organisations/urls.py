"""Web URL routes for FPO Operator dashboard and profile."""

from django.urls import path

from . import views

app_name = "organisations"

urlpatterns = [
    path("fpo/dashboard/", views.fpo_dashboard_view, name="fpo_dashboard"),
    path("fpo/profile/", views.fpo_profile_view, name="fpo_profile"),
]

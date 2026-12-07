"""Web URL routes for Public Crop Catalogue & Admin Catalogue Management."""

from django.urls import path

from . import views

app_name = "crops"

urlpatterns = [
    path("crops/", views.public_crop_catalogue_view, name="catalogue_list"),
    path("crops/<str:crop_id>/", views.public_crop_detail_view, name="crop_detail"),
    path("admin-portal/catalogue/", views.admin_catalogue_view, name="admin_catalogue"),
    path("admin-portal/catalogue/seed/", views.admin_seed_catalogue_view, name="admin_seed_catalogue"),
]

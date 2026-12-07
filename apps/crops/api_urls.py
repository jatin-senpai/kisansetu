"""DRF API URL routes for Crop Catalogue."""

from django.urls import path

from . import api_views

app_name = "crops_api"

urlpatterns = [
    path("crops/", api_views.CropListCreateAPIView.as_view(), name="crop_list"),
    path("crops/<str:crop_id>/", api_views.CropDetailAPIView.as_view(), name="crop_detail"),
    path("crops/<str:crop_id>/varieties/", api_views.CropVarietiesAPIView.as_view(), name="crop_varieties"),
    path("units/", api_views.UnitListCreateAPIView.as_view(), name="unit_list"),
    path("quality-grades/", api_views.QualityGradeListCreateAPIView.as_view(), name="grade_list"),
]

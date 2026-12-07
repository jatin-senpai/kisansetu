"""API URL patterns for /api/logistics/."""

from django.urls import path

from . import api_views

app_name = "logistics_api"

urlpatterns = [
    path("transporters/", api_views.ActiveTransportersAPIView.as_view(), name="api_active_transporters"),
    path("jobs/", api_views.TransportJobListAPIView.as_view(), name="api_jobs_list"),
    path("jobs/<str:job_id>/", api_views.TransportJobDetailAPIView.as_view(), name="api_job_detail"),
    path("jobs/<str:job_id>/status/", api_views.UpdateTransportStatusAPIView.as_view(), name="api_job_status"),
    path("orders/<str:order_id>/assign/", api_views.AssignTransportJobAPIView.as_view(), name="api_assign_order_transport"),
]

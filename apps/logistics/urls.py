"""Web URL patterns for Transporter job workflow and Order transport assignment."""

from django.urls import path

from . import views

app_name = "logistics"

urlpatterns = [
    path("transporter/jobs/", views.transporter_jobs_view, name="transporter_jobs"),
    path("transporter/jobs/<str:job_id>/", views.transporter_job_detail_view, name="transporter_job_detail"),
    path(
        "transporter/jobs/<str:job_id>/status/",
        views.transporter_update_status_view,
        name="transporter_update_status",
    ),
    path(
        "orders/<str:order_id>/assign-transport/",
        views.assign_order_transport_view,
        name="assign_order_transport",
    ),
]

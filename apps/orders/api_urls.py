"""DRF API URL routes for Orders & Off-Platform Payments."""

from django.urls import path

from . import api_views

app_name = "orders_api"

urlpatterns = [
    path("", api_views.OrderListAPIView.as_view(), name="order_list"),
    path("<str:order_id>/", api_views.OrderDetailAPIView.as_view(), name="order_detail"),
    path("<str:order_id>/cancel/", api_views.OrderCancelAPIView.as_view(), name="order_cancel"),
    path("<str:order_id>/complete/", api_views.OrderCompleteAPIView.as_view(), name="order_complete"),
    path("<str:order_id>/payments/", api_views.OrderDeclarePaymentAPIView.as_view(), name="declare_payment"),
    path(
        "<str:order_id>/payments/<str:payment_id>/settle/",
        api_views.OrderSettlePaymentAPIView.as_view(),
        name="settle_payment",
    ),
]

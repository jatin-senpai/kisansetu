"""Web URL routes for Offer Acceptance, Orders, and Off-Platform Payments."""

from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    # Offer acceptance
    path("farmer/offers/<str:offer_id>/accept/", views.farmer_accept_offer_view, name="farmer_accept_offer"),
    path("fpo/offers/<str:offer_id>/accept/", views.fpo_accept_offer_view, name="fpo_accept_offer"),
    # Order lists & details
    path("farmer/orders/", views.farmer_orders_list_view, name="farmer_orders"),
    path("farmer/orders/<str:order_id>/", views.farmer_order_detail_view, name="farmer_order_detail"),
    path("buyer/orders/", views.buyer_orders_list_view, name="buyer_orders"),
    path("buyer/orders/<str:order_id>/", views.buyer_order_detail_view, name="buyer_order_detail"),
    path("fpo/orders/", views.fpo_orders_list_view, name="fpo_orders"),
    path("fpo/orders/<str:order_id>/", views.fpo_order_detail_view, name="fpo_order_detail"),
    # Order & payment actions
    path("orders/<str:order_id>/cancel/", views.order_cancel_view, name="order_cancel"),
    path("orders/<str:order_id>/complete/", views.order_complete_view, name="order_complete"),
    path("buyer/orders/<str:order_id>/payments/declare/", views.buyer_declare_payment_view, name="buyer_declare_payment"),
    path("orders/<str:order_id>/payments/<str:payment_id>/settle/", views.seller_settle_payment_view, name="seller_settle_payment"),
]

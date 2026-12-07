"""Web template views for Offer Acceptance, Orders, and Off-Platform Payments."""

from __future__ import annotations

import uuid

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from apps.listings.serializers import rupees_to_paise
from apps.logistics.services import get_transport_jobs_for_order, list_active_transporters
from apps.logistics.state_machine import VEHICLE_TYPES
from services.firebase.exceptions import FirebaseServiceError

from .serializers import AcceptOfferSerializer, DeclarePaymentSerializer
from .services import (
    accept_offer_and_create_order,
    cancel_order,
    complete_order,
    declare_off_platform_payment,
    get_order_detail_bundle,
    list_orders_for_user,
    settle_payment_record,
)
from .state_machine import PAYMENT_METHODS


def _accept_offer_action(request, offer_id: str, role_mode: str):
    idem_key = request.POST.get("idempotencyKey") or f"idem_acc_{uuid.uuid4().hex[:16]}"
    serializer = AcceptOfferSerializer(
        data={
            "deliveryDestinationSummary": request.POST.get("deliveryDestinationSummary", ""),
            "idempotencyKey": idem_key,
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
        return redirect(
            "offers:fpo_offer_detail" if role_mode == "fpo_operator" else "offers:farmer_offer_detail",
            offer_id=offer_id,
        )

    try:
        order_doc, _ = accept_offer_and_create_order(
            request.firebase_user, offer_id, serializer.validated_data
        )
        messages.success(
            request,
            f"Offer accepted! Order {order_doc['orderId']} created with locked terms.",
        )
        return redirect(
            "orders:fpo_order_detail" if role_mode == "fpo_operator" else "orders:farmer_order_detail",
            order_id=order_doc["orderId"],
        )
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
        return redirect(
            "offers:fpo_offer_detail" if role_mode == "fpo_operator" else "offers:farmer_offer_detail",
            offer_id=offer_id,
        )


@role_required("farmer")
@require_POST
def farmer_accept_offer_view(request, offer_id: str):
    return _accept_offer_action(request, offer_id, "farmer")


@role_required("fpo_operator")
@require_POST
def fpo_accept_offer_view(request, offer_id: str):
    return _accept_offer_action(request, offer_id, "fpo_operator")


def _orders_list(request, role_mode: str):
    orders = []
    firebase_error = None
    try:
        orders = list_orders_for_user(request.firebase_user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)
    return render(
        request,
        "orders/orders_list.html",
        {
            "page_title": "Orders — KisanSetu",
            "role_mode": role_mode,
            "orders": orders,
            "firebase_error": firebase_error,
        },
    )


def _order_detail(request, order_id: str, role_mode: str):
    try:
        bundle = get_order_detail_bundle(request.firebase_user, order_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect(f"orders:{'fpo' if role_mode == 'fpo_operator' else role_mode}_orders")
    if bundle is None:
        raise Http404("Order not found.")

    transport_jobs = []
    active_transporters = []
    try:
        transport_jobs = get_transport_jobs_for_order(order_id)
        if bundle["order"].get("orderStatus") in ("confirmed", "transport_assigned"):
            active_transporters = list_active_transporters()
    except FirebaseServiceError:
        pass

    return render(
        request,
        "orders/order_detail.html",
        {
            "page_title": f"Order {order_id} — KisanSetu",
            "role_mode": role_mode,
            "payment_methods": PAYMENT_METHODS,
            "payment_idem_key": f"idem_pay_{uuid.uuid4().hex[:16]}",
            "transport_jobs": transport_jobs,
            "active_transporters": active_transporters,
            "vehicle_types": VEHICLE_TYPES,
            "can_assign_transport": bundle["order"].get("orderStatus") in ("confirmed", "transport_assigned"),
            **bundle,
        },
    )


@role_required("farmer")
def farmer_orders_list_view(request):
    return _orders_list(request, "farmer")


@role_required("farmer")
def farmer_order_detail_view(request, order_id: str):
    return _order_detail(request, order_id, "farmer")


@role_required("buyer")
def buyer_orders_list_view(request):
    return _orders_list(request, "buyer")


@role_required("buyer")
def buyer_order_detail_view(request, order_id: str):
    return _order_detail(request, order_id, "buyer")


@role_required("fpo_operator")
def fpo_orders_list_view(request):
    return _orders_list(request, "fpo_operator")


@role_required("fpo_operator")
def fpo_order_detail_view(request, order_id: str):
    return _order_detail(request, order_id, "fpo_operator")


@role_required("buyer")
@require_POST
def buyer_declare_payment_view(request, order_id: str):
    try:
        amount_paise = rupees_to_paise(request.POST.get("amountInr", ""))
    except ValueError as exc:
        messages.error(request, f"Payment amount: {exc}")
        return redirect("orders:buyer_order_detail", order_id=order_id)

    serializer = DeclarePaymentSerializer(
        data={
            "paymentMethod": request.POST.get("paymentMethod", "neft"),
            "amountPaise": amount_paise,
            "transactionReference": request.POST.get("transactionReference", ""),
            "idempotencyKey": request.POST.get("idempotencyKey") or f"idem_pay_{uuid.uuid4().hex[:16]}",
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
    else:
        try:
            declare_off_platform_payment(request.firebase_user, order_id, serializer.validated_data)
            messages.success(request, "Off-platform payment declared for seller verification.")
        except (PermissionDenied, FirebaseServiceError) as exc:
            messages.error(request, str(exc))
    return redirect("orders:buyer_order_detail", order_id=order_id)


@role_required("farmer", "fpo_operator")
@require_POST
def seller_settle_payment_view(request, order_id: str, payment_id: str):
    role_prefix = "fpo" if request.firebase_user.role == "fpo_operator" else "farmer"
    try:
        settle_payment_record(request.firebase_user, order_id, payment_id)
        messages.success(request, "Payment marked as settled.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect(f"orders:{role_prefix}_order_detail", order_id=order_id)


@role_required("farmer", "fpo_operator", "buyer")
@require_POST
def order_cancel_view(request, order_id: str):
    role = request.firebase_user.role
    role_prefix = "fpo" if role == "fpo_operator" else role
    try:
        cancel_order(request.firebase_user, order_id, request.POST.get("reason", ""))
        messages.info(request, "Order cancelled and reserved quantity restored to listing.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect(f"orders:{role_prefix}_order_detail", order_id=order_id)


@role_required("farmer", "fpo_operator")
@require_POST
def order_complete_view(request, order_id: str):
    role_prefix = "fpo" if request.firebase_user.role == "fpo_operator" else "farmer"
    try:
        complete_order(request.firebase_user, order_id, request.POST.get("reason", ""))
        messages.success(request, "Order marked as completed.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect(f"orders:{role_prefix}_order_detail", order_id=order_id)

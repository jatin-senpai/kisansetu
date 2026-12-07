"""Admin portal web views (Users, Verifications, Listing Moderation, Orders & Disputes)."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import redirect, render

from services.firebase.exceptions import FirebaseServiceError

from .admin_services import (
    list_all_listings_for_moderation,
    list_all_orders_for_admin,
    list_all_users,
    list_verification_records,
    moderate_listing,
    review_verification_record,
    update_order_dispute_status,
    update_user_account_status,
)
from .constants import VALID_ROLES
from .permissions import role_required


@role_required("admin")
def admin_users_view(request):
    if request.method == "POST":
        try:
            update_user_account_status(
                request.firebase_user,
                request.POST.get("uid", ""),
                request.POST.get("accountStatus", ""),
            )
            messages.success(request, "User account status updated.")
        except FirebaseServiceError as exc:
            messages.error(request, str(exc))
        return redirect("accounts:admin_users")

    role_filter = request.GET.get("role", "").strip()
    status_filter = request.GET.get("status", "").strip()
    users = []
    firebase_error = None
    try:
        users = list_all_users(role_filter=role_filter, status_filter=status_filter)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "dashboards/admin_users.html",
        {
            "page_title": "User Management — Admin",
            "users": users,
            "roles": VALID_ROLES,
            "role_filter": role_filter,
            "status_filter": status_filter,
            "firebase_error": firebase_error,
        },
    )


@role_required("admin")
def admin_verifications_view(request):
    if request.method == "POST":
        try:
            review_verification_record(
                request.firebase_user,
                request.POST.get("verificationId", ""),
                request.POST.get("decision", ""),
                request.POST.get("rejectionReason", ""),
            )
            messages.success(request, "Verification decision saved.")
        except FirebaseServiceError as exc:
            messages.error(request, str(exc))
        return redirect("accounts:admin_verifications")

    status_filter = request.GET.get("status", "").strip()
    records = []
    firebase_error = None
    try:
        records = list_verification_records(status_filter=status_filter)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "dashboards/admin_verifications.html",
        {
            "page_title": "Verification Requests — Admin",
            "records": records,
            "status_filter": status_filter,
            "firebase_error": firebase_error,
        },
    )


@role_required("admin")
def admin_listings_moderation_view(request):
    if request.method == "POST":
        try:
            moderate_listing(
                request.firebase_user,
                request.POST.get("listingId", ""),
                request.POST.get("newStatus", ""),
                request.POST.get("reason", ""),
            )
            messages.success(request, "Listing moderation action applied.")
        except FirebaseServiceError as exc:
            messages.error(request, str(exc))
        return redirect("accounts:admin_listings")

    status_filter = request.GET.get("status", "").strip()
    listings = []
    firebase_error = None
    try:
        listings = list_all_listings_for_moderation(status_filter=status_filter)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "dashboards/admin_listings.html",
        {
            "page_title": "Listing Moderation — Admin",
            "listings": listings,
            "status_filter": status_filter,
            "firebase_error": firebase_error,
        },
    )


@role_required("admin")
def admin_orders_disputes_view(request):
    if request.method == "POST":
        try:
            update_order_dispute_status(
                request.firebase_user,
                request.POST.get("orderId", ""),
                request.POST.get("targetStatus", ""),
                request.POST.get("reason", ""),
            )
            messages.success(request, "Order dispute status updated.")
        except FirebaseServiceError as exc:
            messages.error(request, str(exc))
        return redirect("accounts:admin_orders")

    status_filter = request.GET.get("status", "").strip()
    orders = []
    firebase_error = None
    try:
        orders = list_all_orders_for_admin(status_filter=status_filter)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "dashboards/admin_orders.html",
        {
            "page_title": "Orders & Disputes — Admin",
            "orders": orders,
            "status_filter": status_filter,
            "firebase_error": firebase_error,
        },
    )

"""Web template views for Transporter Jobs, Status Updates, and Order Transport Assignment."""

from __future__ import annotations

from datetime import datetime, timezone

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from apps.listings.serializers import rupees_to_paise
from services.firebase.exceptions import FirebaseServiceError

from .serializers import AssignTransportJobSerializer, UpdateTransportStatusSerializer
from .services import (
    assign_transport_job,
    get_transport_job_detail,
    list_transport_jobs_for_user,
    update_transport_job_status,
)
from .state_machine import ALLOWED_TRANSPORT_TRANSITIONS, TRANSPORT_BADGE_META


def _order_detail_redirect(role: str, order_id: str):
    if role == "farmer":
        return redirect("orders:farmer_order_detail", order_id=order_id)
    if role == "buyer":
        return redirect("orders:buyer_order_detail", order_id=order_id)
    if role == "fpo_operator":
        return redirect("orders:fpo_order_detail", order_id=order_id)
    return redirect("accounts:admin_orders")


def _parse_pickup_iso(raw_dt: str) -> str:
    cleaned = (raw_dt or "").strip()
    if not cleaned:
        return ""
    if cleaned.endswith("Z") and "T" in cleaned and len(cleaned) >= 19:
        return cleaned
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    return cleaned


@role_required("transporter", "admin")
def transporter_jobs_view(request):
    jobs = []
    firebase_error = None
    try:
        jobs = list_transport_jobs_for_user(request.firebase_user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "logistics/transporter_jobs.html",
        {
            "page_title": "Assigned Transport Jobs — KisanSetu",
            "jobs": jobs,
            "firebase_error": firebase_error,
        },
    )


@role_required("transporter", "admin")
def transporter_job_detail_view(request, job_id: str):
    try:
        bundle = get_transport_job_detail(request.firebase_user, job_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("logistics:transporter_jobs")
    if bundle is None:
        raise Http404("Transport job not found.")

    current_status = bundle["job"].get("transportStatus", "")
    next_statuses = [
        {
            "code": code,
            "label": TRANSPORT_BADGE_META.get(code, (code, "secondary"))[0],
        }
        for code in sorted(ALLOWED_TRANSPORT_TRANSITIONS.get(current_status, set()))
    ]

    return render(
        request,
        "logistics/transporter_job_detail.html",
        {
            "page_title": f"Transport Job {job_id} — KisanSetu",
            "next_statuses": next_statuses,
            **bundle,
        },
    )


@role_required("transporter", "admin")
@require_POST
def transporter_update_status_view(request, job_id: str):
    serializer = UpdateTransportStatusSerializer(
        data={
            "targetStatus": request.POST.get("targetStatus", ""),
            "proofOfDeliveryRef": request.POST.get("proofOfDeliveryRef", ""),
            "notes": request.POST.get("notes", ""),
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
        return redirect("logistics:transporter_job_detail", job_id=job_id)

    try:
        updated = update_transport_job_status(
            request.firebase_user, job_id, serializer.validated_data
        )
        messages.success(
            request,
            f"Transport job {job_id} updated to {updated['statusLabel']}.",
        )
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect("logistics:transporter_job_detail", job_id=job_id)


@role_required("farmer", "buyer", "fpo_operator", "admin")
@require_POST
def assign_order_transport_view(request, order_id: str):
    try:
        freight_paise = rupees_to_paise(request.POST.get("freightFeeInr", "0"))
    except ValueError as exc:
        messages.error(request, str(exc))
        return _order_detail_redirect(request.firebase_user.role, order_id)

    serializer = AssignTransportJobSerializer(
        data={
            "transporterUid": request.POST.get("transporterUid", ""),
            "vehicleNumber": request.POST.get("vehicleNumber", ""),
            "vehicleType": request.POST.get("vehicleType", ""),
            "scheduledPickupAt": _parse_pickup_iso(request.POST.get("scheduledPickupAt", "")),
            "freightFeePaise": freight_paise,
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
        return _order_detail_redirect(request.firebase_user.role, order_id)

    try:
        job = assign_transport_job(
            request.firebase_user, order_id, serializer.validated_data
        )
        messages.success(
            request,
            f"Transport job {job['jobId']} assigned (Vehicle {job['vehicleNumber']}).",
        )
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return _order_detail_redirect(request.firebase_user.role, order_id)

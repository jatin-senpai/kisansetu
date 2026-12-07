"""Role-protected web views for FPO Operators."""

from __future__ import annotations

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from apps.accounts.constants import DISTRICTS_BY_STATE
from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from services.firebase.exceptions import FirebaseServiceError

from .serializers import ORG_TYPES, FPOOrganisationSerializer
from .services import get_fpo_bundle_for_operator, upsert_fpo_organisation


@role_required("fpo_operator")
def fpo_dashboard_view(request):
    """Render FPO Operator workspace dashboard (Milestone 2)."""
    user = request.firebase_user
    bundle = get_fpo_bundle_for_operator(user.uid)
    return render(
        request,
        "dashboards/fpo_dashboard.html",
        {
            "page_title": "FPO Dashboard — KisanSetu",
            "bundle": bundle,
            "profile_complete": bundle["isComplete"],
        },
    )


@role_required("fpo_operator")
def fpo_profile_view(request):
    """Create or edit the signed-in FPO Operator's organisation record."""
    user = request.firebase_user
    bundle = get_fpo_bundle_for_operator(user.uid)

    if request.method == "POST":
        payload = {
            "orgName": request.POST.get("orgName", ""),
            "orgType": request.POST.get("orgType", "fpo"),
            "registrationNumber": request.POST.get("registrationNumber", ""),
            "stateCode": request.POST.get("stateCode", user.state_code),
            "districtName": request.POST.get("districtName", ""),
            "blockName": request.POST.get("blockName", ""),
            "contactPhoneMasked": request.POST.get("contactPhoneMasked", ""),
            "memberCount": request.POST.get("memberCount", 0),
        }
        serializer = FPOOrganisationSerializer(data=payload)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                upsert_fpo_organisation(user.uid, user.role, serializer.validated_data)
                messages.success(request, "FPO organisation profile saved to Firebase RTDB.")
                return redirect("organisations:fpo_dashboard")
            except (PermissionDenied, FirebaseServiceError) as exc:
                messages.error(request, str(exc))

    return render(
        request,
        "profiles/fpo_profile_form.html",
        {
            "page_title": "FPO Organisation Profile — KisanSetu",
            "bundle": bundle,
            "org_types": ORG_TYPES,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
        },
    )

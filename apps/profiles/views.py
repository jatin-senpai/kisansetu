"""Role-protected dashboard and profile views for Farmers, Buyers, and Transporters."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import redirect, render

from apps.accounts.constants import DISTRICTS_BY_STATE
from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from services.firebase.exceptions import FirebaseServiceError

from .serializers import (
    BUYER_TYPES,
    BuyerProfileSerializer,
    FarmerProfileSerializer,
    TransporterProfileSerializer,
)
from .services import (
    get_buyer_profile_bundle,
    get_farmer_profile_bundle,
    get_transporter_profile_bundle,
    upsert_buyer_profile,
    upsert_farmer_profile,
    upsert_transporter_profile,
)


@role_required("farmer")
def farmer_dashboard_view(request):
    """Render Farmer workspace dashboard (Milestone 2)."""
    user = request.firebase_user
    bundle = get_farmer_profile_bundle(user.uid)
    return render(
        request,
        "dashboards/farmer_dashboard.html",
        {
            "page_title": "Farmer Dashboard — KisanSetu",
            "bundle": bundle,
            "profile_complete": bundle["isComplete"],
        },
    )


@role_required("farmer")
def farmer_profile_view(request):
    """Create or edit the signed-in Farmer's profile."""
    user = request.firebase_user
    bundle = get_farmer_profile_bundle(user.uid)

    if request.method == "POST":
        payload = {
            "fullName": request.POST.get("fullName", ""),
            "phoneNumber": request.POST.get("phoneNumber", ""),
            "stateCode": request.POST.get("stateCode", user.state_code),
            "districtName": request.POST.get("districtName", ""),
            "preferredLanguage": request.POST.get("preferredLanguage", user.preferred_language),
            "totalFarmsCount": request.POST.get("totalFarmsCount", 0),
            "totalCultivatedAcres": request.POST.get("totalCultivatedAcres", 0),
            "payoutAccountMasked": request.POST.get("payoutAccountMasked", ""),
            "primaryCropIds": request.POST.get("primaryCropIds", ""),
            "preferredMandiIds": request.POST.get("preferredMandiIds", ""),
        }
        serializer = FarmerProfileSerializer(data=payload)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                upsert_farmer_profile(user.uid, user.role, serializer.validated_data)
                messages.success(request, "Farmer profile saved to Firebase RTDB.")
                return redirect("profiles:farmer_dashboard")
            except FirebaseServiceError as exc:
                messages.error(request, str(exc))

    return render(
        request,
        "profiles/farmer_profile_form.html",
        {
            "page_title": "My Farm Profile — KisanSetu",
            "bundle": bundle,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
        },
    )


@role_required("buyer")
def buyer_dashboard_view(request):
    """Render Buyer workspace dashboard (Milestone 2)."""
    user = request.firebase_user
    bundle = get_buyer_profile_bundle(user.uid)
    return render(
        request,
        "dashboards/buyer_dashboard.html",
        {
            "page_title": "Buyer Dashboard — KisanSetu",
            "bundle": bundle,
            "profile_complete": bundle["isComplete"],
        },
    )


@role_required("buyer")
def buyer_profile_view(request):
    """Create or edit the signed-in Buyer's profile."""
    user = request.firebase_user
    bundle = get_buyer_profile_bundle(user.uid)

    if request.method == "POST":
        operating_states = request.POST.getlist("operatingStates")
        payload = {
            "fullName": request.POST.get("fullName", ""),
            "phoneNumber": request.POST.get("phoneNumber", ""),
            "stateCode": request.POST.get("stateCode", user.state_code),
            "districtName": request.POST.get("districtName", ""),
            "preferredLanguage": request.POST.get("preferredLanguage", user.preferred_language),
            "businessName": request.POST.get("businessName", ""),
            "buyerType": request.POST.get("buyerType", "wholesaler"),
            "gstinMasked": request.POST.get("gstinMasked", ""),
            "mandiLicenseNumber": request.POST.get("mandiLicenseNumber", ""),
            "registeredStateCode": request.POST.get("registeredStateCode", user.state_code),
            "registeredDistrictName": request.POST.get("registeredDistrictName", ""),
            "operatingStates": operating_states,
            "preferredCropIds": request.POST.get("preferredCropIds", ""),
        }
        serializer = BuyerProfileSerializer(data=payload)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                upsert_buyer_profile(user.uid, user.role, serializer.validated_data)
                messages.success(request, "Buyer profile saved to Firebase RTDB.")
                return redirect("profiles:buyer_dashboard")
            except FirebaseServiceError as exc:
                messages.error(request, str(exc))

    return render(
        request,
        "profiles/buyer_profile_form.html",
        {
            "page_title": "Buyer Profile — KisanSetu",
            "bundle": bundle,
            "buyer_types": BUYER_TYPES,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
        },
    )


@role_required("transporter")
def transporter_dashboard_view(request):
    """Render Transporter workspace dashboard (Milestone 2)."""
    user = request.firebase_user
    bundle = get_transporter_profile_bundle(user.uid)
    return render(
        request,
        "dashboards/transporter_dashboard.html",
        {
            "page_title": "Transporter Dashboard — KisanSetu",
            "bundle": bundle,
            "profile_complete": bundle["isComplete"],
        },
    )


@role_required("transporter")
def transporter_profile_view(request):
    """Create or edit the signed-in Transporter's profile and DL/RC verification record."""
    user = request.firebase_user
    bundle = get_transporter_profile_bundle(user.uid)

    if request.method == "POST":
        payload = {
            "fullName": request.POST.get("fullName", ""),
            "phoneNumber": request.POST.get("phoneNumber", ""),
            "stateCode": request.POST.get("stateCode", user.state_code),
            "districtName": request.POST.get("districtName", ""),
            "preferredLanguage": request.POST.get("preferredLanguage", user.preferred_language),
            "drivingLicenseMasked": request.POST.get("drivingLicenseMasked", ""),
        }
        serializer = TransporterProfileSerializer(data=payload)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                upsert_transporter_profile(user.uid, user.role, serializer.validated_data)
                messages.success(request, "Transporter profile saved to Firebase RTDB.")
                return redirect("profiles:transporter_dashboard")
            except FirebaseServiceError as exc:
                messages.error(request, str(exc))

    return render(
        request,
        "profiles/transporter_profile_form.html",
        {
            "page_title": "Transporter Profile — KisanSetu",
            "bundle": bundle,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
        },
    )

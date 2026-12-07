"""Web template views for Farmer and FPO Produce Listing Management."""

from __future__ import annotations

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.constants import DISTRICTS_BY_STATE
from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from apps.crops.services import list_all_varieties, list_crops, list_quality_grades, list_units
from services.firebase.exceptions import FirebaseServiceError

from .serializers import (
    IRRIGATION_TYPES,
    SOIL_TYPES,
    AddFPOMemberSerializer,
    CreateListingSerializer,
    EditListingSerializer,
    FarmCreateSerializer,
    rupees_to_paise,
)
from .services import (
    authorise_fpo_farmer_member,
    create_farm_for_farmer,
    create_listing,
    edit_listing,
    get_listing_for_user,
    list_authorised_fpo_farmers,
    list_farms_for_farmer,
    list_listings_for_user,
    paise_to_rupees_display,
    transition_listing_status,
)
from .state_machine import STATUS_BADGE_META


def _decorate_listing(doc: dict) -> dict:
    item = dict(doc)
    label, badge_color = STATUS_BADGE_META.get(doc.get("listingStatus", ""), ("Unknown", "secondary"))
    item["statusLabel"] = label
    item["statusColor"] = badge_color
    item["askingPriceInr"] = paise_to_rupees_display(doc.get("askingPricePerUnitPaise"))
    item["minAcceptablePriceInr"] = (
        paise_to_rupees_display(doc.get("minAcceptablePricePerUnitPaise"))
        if doc.get("minAcceptablePricePerUnitPaise") is not None
        else None
    )
    return item


def _load_catalogue_form_options():
    return {
        "crops": list_crops(),
        "varieties": list_all_varieties(),
        "units": list_units(),
        "grades": list_quality_grades(),
        "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
        "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
    }


def _extract_listing_form_payload(request, is_create: bool = True) -> tuple[dict | None, str | None]:
    """Parse HTML form fields, converting INR strings safely to integer paise."""
    try:
        asking_paise = rupees_to_paise(request.POST.get("askingPriceInr", ""))
    except ValueError as exc:
        return None, f"Asking price: {exc}"

    min_raw = request.POST.get("minAcceptablePriceInr", "").strip()
    min_paise = None
    if min_raw:
        try:
            min_paise = rupees_to_paise(min_raw)
        except ValueError as exc:
            return None, f"Minimum acceptable price: {exc}"

    payload = {
        "cropId": request.POST.get("cropId", ""),
        "varietyId": request.POST.get("varietyId", ""),
        "gradeId": request.POST.get("gradeId", ""),
        "unitId": request.POST.get("unitId", ""),
        "farmId": request.POST.get("farmId", ""),
        "title": request.POST.get("title", ""),
        "description": request.POST.get("description", ""),
        "totalQuantity": request.POST.get("totalQuantity", ""),
        "askingPricePerUnitPaise": asking_paise,
        "minAcceptablePricePerUnitPaise": min_paise,
        "stateCode": request.POST.get("stateCode", "PB"),
        "districtName": request.POST.get("districtName", ""),
        "pickupLocationSummary": request.POST.get("pickupLocationSummary", ""),
        "harvestDate": request.POST.get("harvestDate", ""),
    }
    if is_create:
        payload["listingStatus"] = request.POST.get("listingStatus", "active")
        if request.POST.get("farmerUid"):
            payload["farmerUid"] = request.POST.get("farmerUid", "")
    return payload, None


@role_required("farmer")
def farmer_listings_view(request):
    user = request.firebase_user
    firebase_error = None
    listings = []
    try:
        listings = [_decorate_listing(doc) for doc in list_listings_for_user(user)]
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    summary = {
        "total": len(listings),
        "active": sum(1 for x in listings if x["listingStatus"] in ("active", "partially_sold")),
        "paused_or_draft": sum(1 for x in listings if x["listingStatus"] in ("paused", "draft")),
        "closed_or_sold": sum(1 for x in listings if x["listingStatus"] in ("closed", "sold", "expired")),
    }
    return render(
        request,
        "listings/farmer_listings.html",
        {
            "page_title": "My Listings — KisanSetu",
            "listings": listings,
            "summary": summary,
            "firebase_error": firebase_error,
        },
    )


@role_required("farmer")
def farmer_create_listing_view(request):
    user = request.firebase_user
    options = {}
    farms = []
    try:
        options = _load_catalogue_form_options()
        farms = list_farms_for_farmer(user.uid)
    except FirebaseServiceError as exc:
        messages.warning(request, str(exc))

    if request.method == "POST":
        payload, err = _extract_listing_form_payload(request, is_create=True)
        if err:
            messages.error(request, err)
        else:
            serializer = CreateListingSerializer(data=payload)
            if not serializer.is_valid():
                for msg in _flatten_serializer_errors(serializer.errors):
                    messages.error(request, msg)
            else:
                try:
                    created = create_listing(user, serializer.validated_data)
                    messages.success(request, f"Listing '{created['title']}' saved successfully.")
                    return redirect("listings:farmer_listing_detail", listing_id=created["listingId"])
                except (PermissionDenied, FirebaseServiceError) as exc:
                    messages.error(request, str(exc))

    return render(
        request,
        "listings/listing_form.html",
        {
            "page_title": "Create Produce Listing — KisanSetu",
            "mode": "create",
            "is_fpo": False,
            "farms": farms,
            "post_url_name": "listings:farmer_create_listing",
            "cancel_url_name": "listings:farmer_listings",
            **options,
        },
    )


@role_required("farmer")
def farmer_create_farm_view(request):
    user = request.firebase_user
    if request.method == "POST":
        serializer = FarmCreateSerializer(data=request.POST)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                farm = create_farm_for_farmer(user, user.uid, serializer.validated_data)
                messages.success(request, f"Farm '{farm['farmName']}' added.")
                return redirect("listings:farmer_create_listing")
            except (PermissionDenied, FirebaseServiceError) as exc:
                messages.error(request, str(exc))

    return render(
        request,
        "listings/farm_form.html",
        {
            "page_title": "Add Farm Parcel — KisanSetu",
            "irrigation_types": IRRIGATION_TYPES,
            "soil_types": SOIL_TYPES,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
        },
    )


@role_required("farmer")
def farmer_listing_detail_view(request, listing_id: str):
    user = request.firebase_user
    try:
        listing = get_listing_for_user(user, listing_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:farmer_listings")
    if listing is None:
        raise Http404("Listing not found.")

    return render(
        request,
        "listings/listing_detail.html",
        {
            "page_title": f"{listing['title']} — KisanSetu",
            "listing": _decorate_listing(listing),
            "is_fpo": False,
        },
    )


@role_required("farmer")
def farmer_edit_listing_view(request, listing_id: str):
    user = request.firebase_user
    try:
        listing = get_listing_for_user(user, listing_id)
        options = _load_catalogue_form_options()
        farms = list_farms_for_farmer(user.uid)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:farmer_listings")
    if listing is None:
        raise Http404("Listing not found.")

    if request.method == "POST":
        payload, err = _extract_listing_form_payload(request, is_create=False)
        if err:
            messages.error(request, err)
        else:
            serializer = EditListingSerializer(data=payload)
            if not serializer.is_valid():
                for msg in _flatten_serializer_errors(serializer.errors):
                    messages.error(request, msg)
            else:
                try:
                    edit_listing(user, listing_id, serializer.validated_data)
                    messages.success(request, "Listing updated successfully.")
                    return redirect("listings:farmer_listing_detail", listing_id=listing_id)
                except (PermissionDenied, FirebaseServiceError) as exc:
                    messages.error(request, str(exc))

    decorated = _decorate_listing(listing)
    decorated["askingPriceInrInput"] = f"{listing['askingPricePerUnitPaise'] / 100:.2f}"
    decorated["minPriceInrInput"] = (
        f"{listing['minAcceptablePricePerUnitPaise'] / 100:.2f}"
        if listing.get("minAcceptablePricePerUnitPaise") is not None
        else ""
    )

    return render(
        request,
        "listings/listing_form.html",
        {
            "page_title": "Edit Produce Listing — KisanSetu",
            "mode": "edit",
            "is_fpo": False,
            "listing": decorated,
            "farms": farms,
            "post_url_name": "listings:farmer_edit_listing",
            "cancel_url_name": "listings:farmer_listing_detail",
            **options,
        },
    )


@role_required("farmer")
@require_POST
def farmer_listing_transition_view(request, listing_id: str, action: str):
    try:
        updated = transition_listing_status(request.firebase_user, listing_id, action)
        messages.success(request, f"Listing status changed to '{updated['listingStatus']}'.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect("listings:farmer_listing_detail", listing_id=listing_id)


# ---------------- FPO Operator Views ----------------


@role_required("fpo_operator")
def fpo_members_view(request):
    user = request.firebase_user
    if request.method == "POST":
        serializer = AddFPOMemberSerializer(data=request.POST)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                member = authorise_fpo_farmer_member(
                    user,
                    serializer.validated_data["farmerIdentifier"],
                    serializer.validated_data["memberRole"],
                )
                messages.success(request, f"Authorised farmer {member['uid']} in your FPO.")
                return redirect("listings:fpo_members")
            except (PermissionDenied, FirebaseServiceError) as exc:
                messages.error(request, str(exc))

    members = []
    firebase_error = None
    try:
        members = list_authorised_fpo_farmers(user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "listings/fpo_members.html",
        {
            "page_title": "FPO Member Management — KisanSetu",
            "members": members,
            "firebase_error": firebase_error,
        },
    )


@role_required("fpo_operator")
def fpo_listings_view(request):
    user = request.firebase_user
    listings = []
    members = []
    firebase_error = None
    try:
        listings = [_decorate_listing(doc) for doc in list_listings_for_user(user)]
        members = list_authorised_fpo_farmers(user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "listings/fpo_listings.html",
        {
            "page_title": "FPO Produce Listings — KisanSetu",
            "listings": listings,
            "members": members,
            "firebase_error": firebase_error,
        },
    )


@role_required("fpo_operator")
def fpo_create_listing_view(request):
    user = request.firebase_user
    options = {}
    members = []
    try:
        options = _load_catalogue_form_options()
        members = list_authorised_fpo_farmers(user)
    except FirebaseServiceError as exc:
        messages.warning(request, str(exc))

    if request.method == "POST":
        payload, err = _extract_listing_form_payload(request, is_create=True)
        if err:
            messages.error(request, err)
        else:
            serializer = CreateListingSerializer(data=payload)
            if not serializer.is_valid():
                for msg in _flatten_serializer_errors(serializer.errors):
                    messages.error(request, msg)
            else:
                try:
                    created = create_listing(user, serializer.validated_data)
                    messages.success(request, f"FPO listing '{created['title']}' created for authorised member.")
                    return redirect("listings:fpo_listing_detail", listing_id=created["listingId"])
                except (PermissionDenied, FirebaseServiceError) as exc:
                    messages.error(request, str(exc))

    return render(
        request,
        "listings/listing_form.html",
        {
            "page_title": "Create FPO Member Listing — KisanSetu",
            "mode": "create",
            "is_fpo": True,
            "authorised_farmers": members,
            "farms": [],
            "post_url_name": "listings:fpo_create_listing",
            "cancel_url_name": "listings:fpo_listings",
            **options,
        },
    )


@role_required("fpo_operator")
def fpo_listing_detail_view(request, listing_id: str):
    user = request.firebase_user
    try:
        listing = get_listing_for_user(user, listing_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:fpo_listings")
    if listing is None:
        raise Http404("Listing not found.")

    return render(
        request,
        "listings/listing_detail.html",
        {
            "page_title": f"{listing['title']} — FPO Listing",
            "listing": _decorate_listing(listing),
            "is_fpo": True,
        },
    )


@role_required("fpo_operator")
def fpo_edit_listing_view(request, listing_id: str):
    user = request.firebase_user
    try:
        listing = get_listing_for_user(user, listing_id)
        options = _load_catalogue_form_options()
        members = list_authorised_fpo_farmers(user)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:fpo_listings")
    if listing is None:
        raise Http404("Listing not found.")

    if request.method == "POST":
        payload, err = _extract_listing_form_payload(request, is_create=False)
        if err:
            messages.error(request, err)
        else:
            serializer = EditListingSerializer(data=payload)
            if not serializer.is_valid():
                for msg in _flatten_serializer_errors(serializer.errors):
                    messages.error(request, msg)
            else:
                try:
                    edit_listing(user, listing_id, serializer.validated_data)
                    messages.success(request, "FPO listing updated successfully.")
                    return redirect("listings:fpo_listing_detail", listing_id=listing_id)
                except (PermissionDenied, FirebaseServiceError) as exc:
                    messages.error(request, str(exc))

    decorated = _decorate_listing(listing)
    decorated["askingPriceInrInput"] = f"{listing['askingPricePerUnitPaise'] / 100:.2f}"
    decorated["minPriceInrInput"] = (
        f"{listing['minAcceptablePricePerUnitPaise'] / 100:.2f}"
        if listing.get("minAcceptablePricePerUnitPaise") is not None
        else ""
    )

    return render(
        request,
        "listings/listing_form.html",
        {
            "page_title": "Edit FPO Listing — KisanSetu",
            "mode": "edit",
            "is_fpo": True,
            "listing": decorated,
            "authorised_farmers": members,
            "farms": [],
            "post_url_name": "listings:fpo_edit_listing",
            "cancel_url_name": "listings:fpo_listing_detail",
            **options,
        },
    )


@role_required("fpo_operator")
@require_POST
def fpo_listing_transition_view(request, listing_id: str, action: str):
    try:
        updated = transition_listing_status(request.firebase_user, listing_id, action)
        messages.success(request, f"FPO listing status changed to '{updated['listingStatus']}'.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect("listings:fpo_listing_detail", listing_id=listing_id)

"""Web template views for Buyer Offer submission, Farmer/FPO Offer inbox, Counteroffers & Comparison."""

from __future__ import annotations

import uuid

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from apps.listings.discovery_services import get_discoverable_listing_detail
from apps.listings.serializers import rupees_to_paise
from services.firebase.exceptions import FirebaseServiceError

from .serializers import CounterOfferSerializer, CreateOfferSerializer
from .services import (
    compare_offers_for_listing,
    counter_offer,
    create_offer,
    get_offer_with_versions,
    list_offers_for_user,
    reject_offer,
    withdraw_offer,
)
from .state_machine import DELIVERY_PREFERENCE_LABELS, DELIVERY_PREFERENCES


@role_required("buyer")
def buyer_create_offer_view(request, listing_id: str):
    """Render and process structured buyer offer submission on a discoverable listing."""
    user = request.firebase_user
    try:
        listing = get_discoverable_listing_detail(listing_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:buyer_browse")

    if listing is None:
        raise Http404("Listing not found or no longer available.")

    idempotency_key = request.POST.get("idempotencyKey") or f"idem_off_{uuid.uuid4().hex[:16]}"

    if request.method == "POST":
        try:
            offered_paise = rupees_to_paise(request.POST.get("offeredPriceInr", ""))
        except ValueError as exc:
            messages.error(request, f"Offered price: {exc}")
            offered_paise = None

        if offered_paise is not None:
            payload = {
                "listingId": listing_id,
                "offeredQuantity": request.POST.get("offeredQuantity", ""),
                "offeredPricePerUnitPaise": offered_paise,
                "deliveryPreference": request.POST.get("deliveryPreference", "farm_pickup"),
                "proposedPickupDate": request.POST.get("proposedPickupDate", ""),
                "buyerNotes": request.POST.get("buyerNotes", ""),
                "idempotencyKey": idempotency_key,
            }
            serializer = CreateOfferSerializer(data=payload)
            if not serializer.is_valid():
                for msg in _flatten_serializer_errors(serializer.errors):
                    messages.error(request, msg)
            else:
                try:
                    offer_doc, _ = create_offer(user, serializer.validated_data)
                    messages.success(request, "Your offer has been submitted to the seller.")
                    return redirect("offers:buyer_offer_detail", offer_id=offer_doc["offerId"])
                except (PermissionDenied, FirebaseServiceError) as exc:
                    messages.error(request, str(exc))

    return render(
        request,
        "offers/buyer_offer_form.html",
        {
            "page_title": f"Submit Offer — {listing['cropName']}",
            "listing": listing,
            "delivery_choices": [(k, DELIVERY_PREFERENCE_LABELS[k]) for k in DELIVERY_PREFERENCES],
            "idempotency_key": idempotency_key,
        },
    )


@role_required("buyer")
def buyer_offers_list_view(request):
    offers = []
    firebase_error = None
    try:
        offers = list_offers_for_user(request.firebase_user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)
    return render(
        request,
        "offers/offers_list.html",
        {
            "page_title": "My Submitted Offers — KisanSetu",
            "role_mode": "buyer",
            "offers": offers,
            "firebase_error": firebase_error,
        },
    )


@role_required("buyer")
def buyer_offer_detail_view(request, offer_id: str):
    try:
        bundle = get_offer_with_versions(request.firebase_user, offer_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("offers:buyer_offers")
    if bundle is None:
        raise Http404("Offer not found.")

    return render(
        request,
        "offers/offer_detail.html",
        {
            "page_title": f"Offer {offer_id} — KisanSetu",
            "role_mode": "buyer",
            **bundle,
        },
    )


@role_required("buyer")
@require_POST
def buyer_counter_offer_view(request, offer_id: str):
    try:
        price_paise = rupees_to_paise(request.POST.get("offeredPriceInr", ""))
    except ValueError as exc:
        messages.error(request, f"Counter price: {exc}")
        return redirect("offers:buyer_offer_detail", offer_id=offer_id)

    serializer = CounterOfferSerializer(
        data={
            "offeredQuantity": request.POST.get("offeredQuantity", ""),
            "offeredPricePerUnitPaise": price_paise,
            "notes": request.POST.get("notes", ""),
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
    else:
        try:
            counter_offer(request.firebase_user, offer_id, serializer.validated_data)
            messages.success(request, "Counteroffer submitted.")
        except (PermissionDenied, FirebaseServiceError) as exc:
            messages.error(request, str(exc))
    return redirect("offers:buyer_offer_detail", offer_id=offer_id)


@role_required("buyer")
@require_POST
def buyer_withdraw_offer_view(request, offer_id: str):
    try:
        withdraw_offer(request.firebase_user, offer_id, request.POST.get("notes", ""))
        messages.info(request, "Offer withdrawn.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect("offers:buyer_offer_detail", offer_id=offer_id)


# ---------------- Farmer & FPO Views ----------------


@role_required("farmer")
def farmer_offers_list_view(request):
    offers = []
    firebase_error = None
    try:
        offers = list_offers_for_user(request.firebase_user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)
    return render(
        request,
        "offers/offers_list.html",
        {
            "page_title": "Incoming Offers — KisanSetu",
            "role_mode": "farmer",
            "offers": offers,
            "firebase_error": firebase_error,
        },
    )


@role_required("farmer")
def farmer_offer_detail_view(request, offer_id: str):
    try:
        bundle = get_offer_with_versions(request.firebase_user, offer_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("offers:farmer_offers")
    if bundle is None:
        raise Http404("Offer not found.")

    return render(
        request,
        "offers/offer_detail.html",
        {
            "page_title": f"Offer {offer_id} — KisanSetu",
            "role_mode": "farmer",
            **bundle,
        },
    )


@role_required("farmer")
def farmer_compare_offers_view(request, listing_id: str):
    try:
        bundle = compare_offers_for_listing(request.firebase_user, listing_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:farmer_listings")
    if bundle is None:
        raise Http404("Listing not found.")

    return render(
        request,
        "offers/compare_offers.html",
        {
            "page_title": f"Compare Offers — {bundle['listing']['title']}",
            "role_mode": "farmer",
            **bundle,
        },
    )


@role_required("farmer")
@require_POST
def farmer_counter_offer_view(request, offer_id: str):
    try:
        price_paise = rupees_to_paise(request.POST.get("offeredPriceInr", ""))
    except ValueError as exc:
        messages.error(request, f"Counter price: {exc}")
        return redirect("offers:farmer_offer_detail", offer_id=offer_id)

    serializer = CounterOfferSerializer(
        data={
            "offeredQuantity": request.POST.get("offeredQuantity", ""),
            "offeredPricePerUnitPaise": price_paise,
            "notes": request.POST.get("notes", ""),
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
    else:
        try:
            counter_offer(request.firebase_user, offer_id, serializer.validated_data)
            messages.success(request, "Counteroffer sent to buyer.")
        except (PermissionDenied, FirebaseServiceError) as exc:
            messages.error(request, str(exc))
    return redirect("offers:farmer_offer_detail", offer_id=offer_id)


@role_required("farmer")
@require_POST
def farmer_reject_offer_view(request, offer_id: str):
    try:
        reject_offer(request.firebase_user, offer_id, request.POST.get("notes", ""))
        messages.info(request, "Offer rejected.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect("offers:farmer_offer_detail", offer_id=offer_id)


@role_required("fpo_operator")
def fpo_offers_list_view(request):
    offers = []
    firebase_error = None
    try:
        offers = list_offers_for_user(request.firebase_user)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)
    return render(
        request,
        "offers/offers_list.html",
        {
            "page_title": "FPO Offers — KisanSetu",
            "role_mode": "fpo_operator",
            "offers": offers,
            "firebase_error": firebase_error,
        },
    )


@role_required("fpo_operator")
def fpo_offer_detail_view(request, offer_id: str):
    try:
        bundle = get_offer_with_versions(request.firebase_user, offer_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("offers:fpo_offers")
    if bundle is None:
        raise Http404("Offer not found.")

    return render(
        request,
        "offers/offer_detail.html",
        {
            "page_title": f"FPO Offer {offer_id} — KisanSetu",
            "role_mode": "fpo_operator",
            **bundle,
        },
    )


@role_required("fpo_operator")
def fpo_compare_offers_view(request, listing_id: str):
    try:
        bundle = compare_offers_for_listing(request.firebase_user, listing_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:fpo_listings")
    if bundle is None:
        raise Http404("Listing not found.")

    return render(
        request,
        "offers/compare_offers.html",
        {
            "page_title": f"Compare FPO Offers — {bundle['listing']['title']}",
            "role_mode": "fpo_operator",
            **bundle,
        },
    )


@role_required("fpo_operator")
@require_POST
def fpo_counter_offer_view(request, offer_id: str):
    try:
        price_paise = rupees_to_paise(request.POST.get("offeredPriceInr", ""))
    except ValueError as exc:
        messages.error(request, f"Counter price: {exc}")
        return redirect("offers:fpo_offer_detail", offer_id=offer_id)

    serializer = CounterOfferSerializer(
        data={
            "offeredQuantity": request.POST.get("offeredQuantity", ""),
            "offeredPricePerUnitPaise": price_paise,
            "notes": request.POST.get("notes", ""),
        }
    )
    if not serializer.is_valid():
        for msg in _flatten_serializer_errors(serializer.errors):
            messages.error(request, msg)
    else:
        try:
            counter_offer(request.firebase_user, offer_id, serializer.validated_data)
            messages.success(request, "Counteroffer sent to buyer.")
        except (PermissionDenied, FirebaseServiceError) as exc:
            messages.error(request, str(exc))
    return redirect("offers:fpo_offer_detail", offer_id=offer_id)


@role_required("fpo_operator")
@require_POST
def fpo_reject_offer_view(request, offer_id: str):
    try:
        reject_offer(request.firebase_user, offer_id, request.POST.get("notes", ""))
        messages.info(request, "Offer rejected.")
    except (PermissionDenied, FirebaseServiceError) as exc:
        messages.error(request, str(exc))
    return redirect("offers:fpo_offer_detail", offer_id=offer_id)

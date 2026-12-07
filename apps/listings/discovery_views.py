"""Web template views for Buyer Discovery & Listing Inspection (Milestone 4)."""

from __future__ import annotations

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render

from apps.accounts.constants import DISTRICTS_BY_STATE
from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from apps.crops.services import list_all_varieties, list_crops, list_quality_grades
from services.firebase.exceptions import FirebaseServiceError

from .discovery_serializers import SORT_OPTIONS, ListingDiscoveryFilterSerializer
from .discovery_services import get_discoverable_listing_detail, search_discoverable_listings


@role_required("buyer")
def buyer_browse_listings_view(request):
    """Buyer discovery page with search, crop, variety, district, quantity, and price filters."""
    filter_ser = ListingDiscoveryFilterSerializer(data=request.GET)
    filters = {}
    if filter_ser.is_valid():
        filters = filter_ser.validated_data
    else:
        for msg in _flatten_serializer_errors(filter_ser.errors):
            messages.warning(request, msg)

    listings = []
    crops = []
    varieties = []
    grades = []
    firebase_error = None

    try:
        listings = search_discoverable_listings(filters)
        crops = list_crops()
        varieties = list_all_varieties()
        grades = list_quality_grades()
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "listings/buyer_browse.html",
        {
            "page_title": "Browse Crops — Buyer Discovery",
            "listings": listings,
            "crops": crops,
            "varieties": varieties,
            "grades": grades,
            "sort_options": SORT_OPTIONS,
            "filters": {
                "q": request.GET.get("q", ""),
                "cropId": request.GET.get("cropId", ""),
                "varietyId": request.GET.get("varietyId", ""),
                "gradeId": request.GET.get("gradeId", ""),
                "stateCode": request.GET.get("stateCode", ""),
                "districtName": request.GET.get("districtName", ""),
                "minQuantity": request.GET.get("minQuantity", ""),
                "maxQuantity": request.GET.get("maxQuantity", ""),
                "minPriceInr": request.GET.get("minPriceInr", ""),
                "maxPriceInr": request.GET.get("maxPriceInr", ""),
                "sort": request.GET.get("sort", "newest"),
            },
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
            "firebase_error": firebase_error,
        },
    )


@role_required("buyer")
def buyer_listing_detail_view(request, listing_id: str):
    """Show buyer-safe listing details and public seller badge (offer submission arrives in M5)."""
    try:
        listing = get_discoverable_listing_detail(listing_id)
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
        return redirect("listings:buyer_browse")

    if listing is None:
        raise Http404("Listing not found or no longer open.")

    return render(
        request,
        "listings/buyer_listing_detail.html",
        {
            "page_title": f"{listing['title']} — KisanSetu",
            "listing": listing,
        },
    )

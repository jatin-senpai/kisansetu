"""
Buyer Discovery query & privacy-sanitization services backed by RTDB indexes.

Privacy guarantee:
- Private farmer fields (phoneNumber, email, payoutAccountMasked, exact farm coordinates,
  and `minAcceptablePricePerUnitPaise`) are NEVER included in buyer discovery payloads.
- Only `/publicProfiles/{farmerUid}` summary fields and coarse `pickupLocationSummary`
  are exposed to buyers.
"""

from __future__ import annotations

from typing import Any

from services.firebase.rtdb import query_by_child, read_node, utc_now_iso

from .services import make_district_slug, paise_to_rupees_display
from .state_machine import STATUS_BADGE_META

DISCOVERABLE_STATUSES = ("active", "partially_sold")


def _safe_public_seller_profile(public_doc: Any, fallback_state: str, fallback_district: str) -> dict[str, Any]:
    doc = public_doc if isinstance(public_doc, dict) else {}
    return {
        "displayName": doc.get("displayName") or "Verified Seller",
        "role": doc.get("role") or "farmer",
        "stateName": doc.get("stateName") or fallback_state,
        "districtName": doc.get("districtName") or fallback_district,
        "orgId": doc.get("orgId"),
        "orgName": doc.get("orgName"),
        "verificationBadge": doc.get("verificationBadge") or "unverified",
        "completedOrdersCount": int(doc.get("completedOrdersCount") or 0),
    }


def sanitize_listing_for_buyer(
    listing_doc: dict[str, Any],
    public_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a strict buyer-safe projection of a listing (no floor price or private farmer data)."""
    status_val = listing_doc.get("listingStatus", "")
    status_label, status_color = STATUS_BADGE_META.get(status_val, ("Unknown", "secondary"))
    asking_paise = int(listing_doc.get("askingPricePerUnitPaise", 0))

    return {
        "listingId": listing_doc["listingId"],
        "farmerUid": listing_doc["farmerUid"],
        "orgId": listing_doc.get("orgId"),
        "cropId": listing_doc["cropId"],
        "cropName": listing_doc["cropName"],
        "varietyId": listing_doc["varietyId"],
        "varietyName": listing_doc["varietyName"],
        "gradeId": listing_doc["gradeId"],
        "gradeCode": listing_doc["gradeCode"],
        "title": listing_doc["title"],
        "description": listing_doc.get("description", ""),
        "totalQuantity": int(listing_doc.get("totalQuantity", 0)),
        "availableQuantity": int(listing_doc.get("availableQuantity", 0)),
        "reservedQuantity": int(listing_doc.get("reservedQuantity", 0)),
        "unitId": listing_doc["unitId"],
        "unitCode": listing_doc["unitCode"],
        "askingPricePerUnitPaise": asking_paise,
        "askingPriceInr": paise_to_rupees_display(asking_paise),
        "currency": listing_doc.get("currency", "INR"),
        "stateCode": listing_doc["stateCode"],
        "stateName": listing_doc["stateName"],
        "districtName": listing_doc["districtName"],
        "districtSlug": listing_doc["districtSlug"],
        "pickupLocationSummary": listing_doc["pickupLocationSummary"],
        "nearestMandiId": listing_doc.get("nearestMandiId"),
        "harvestDate": listing_doc["harvestDate"],
        "listingStatus": status_val,
        "statusLabel": status_label,
        "statusColor": status_color,
        "activeOfferCount": int(listing_doc.get("activeOfferCount", 0)),
        "expiresAt": listing_doc.get("expiresAt"),
        "createdAt": listing_doc.get("createdAt"),
        "updatedAt": listing_doc.get("updatedAt"),
        "sellerPublicProfile": _safe_public_seller_profile(
            public_profile,
            fallback_state=listing_doc.get("stateName", ""),
            fallback_district=listing_doc.get("districtName", ""),
        ),
    }


def _is_discoverable(doc: Any, now_iso: str) -> bool:
    if not isinstance(doc, dict):
        return False
    if doc.get("listingStatus") not in DISCOVERABLE_STATUSES:
        return False
    if int(doc.get("availableQuantity", 0)) <= 0:
        return False
    expires_at = doc.get("expiresAt")
    if expires_at and str(expires_at) <= now_iso:
        return False
    return True


def _fetch_candidate_listings(filters: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Use the most selective RTDB secondary index first:
    1. `/indexes/listingsByCrop/{cropId}` when `cropId` is provided.
    2. `/indexes/listingsByDistrict/{stateCode}_{districtSlug}` when state + district are provided.
    3. `orderByChild('listingStatus').equal_to(...)` for `active` and `partially_sold`.
    """
    crop_id = filters.get("cropId")
    state_code = filters.get("stateCode")
    district_name = filters.get("districtName")

    if crop_id:
        idx = read_node(f"/indexes/listingsByCrop/{crop_id}") or {}
        candidate_ids = [
            lid
            for lid, summary in idx.items()
            if isinstance(summary, dict) and summary.get("listingStatus") in DISCOVERABLE_STATUSES
        ] if isinstance(idx, dict) else []
        docs = [read_node(f"/listings/{lid}") for lid in candidate_ids]
        return [d for d in docs if isinstance(d, dict)]

    if state_code and district_name:
        district_key = f"{state_code}_{make_district_slug(district_name)}"
        idx = read_node(f"/indexes/listingsByDistrict/{district_key}") or {}
        candidate_ids = [
            lid
            for lid, summary in idx.items()
            if isinstance(summary, dict) and summary.get("listingStatus") in DISCOVERABLE_STATUSES
        ] if isinstance(idx, dict) else []
        docs = [read_node(f"/listings/{lid}") for lid in candidate_ids]
        return [d for d in docs if isinstance(d, dict)]

    active_map = query_by_child("/listings", "listingStatus", equal_to="active")
    partial_map = query_by_child("/listings", "listingStatus", equal_to="partially_sold")
    merged = {}
    if isinstance(active_map, dict):
        merged.update(active_map)
    if isinstance(partial_map, dict):
        merged.update(partial_map)
    return [v for v in merged.values() if isinstance(v, dict)]


def search_discoverable_listings(filters: dict[str, Any]) -> list[dict[str, Any]]:
    """Search, filter, sort, and sanitize discoverable listings for buyers."""
    now_iso = utc_now_iso()
    candidates = _fetch_candidate_listings(filters)

    q = filters.get("q", "").lower()
    crop_id = filters.get("cropId")
    variety_id = filters.get("varietyId")
    grade_id = filters.get("gradeId")
    state_code = filters.get("stateCode")
    district_name = filters.get("districtName", "").lower()
    min_qty = filters.get("minQuantity")
    max_qty = filters.get("maxQuantity")
    min_paise = filters.get("minPricePaise")
    max_paise = filters.get("maxPricePaise")

    matched: list[dict[str, Any]] = []
    public_profile_cache: dict[str, dict[str, Any]] = {}

    for doc in candidates:
        if not _is_discoverable(doc, now_iso):
            continue
        if crop_id and doc.get("cropId") != crop_id:
            continue
        if variety_id and doc.get("varietyId") != variety_id:
            continue
        if grade_id and doc.get("gradeId") != grade_id:
            continue
        if state_code and doc.get("stateCode") != state_code:
            continue
        if district_name and district_name not in str(doc.get("districtName", "")).lower():
            continue

        avail_qty = int(doc.get("availableQuantity", 0))
        if min_qty is not None and avail_qty < min_qty:
            continue
        if max_qty is not None and avail_qty > max_qty:
            continue

        asking_paise = int(doc.get("askingPricePerUnitPaise", 0))
        if min_paise is not None and asking_paise < min_paise:
            continue
        if max_paise is not None and asking_paise > max_paise:
            continue

        if q:
            haystack = " ".join(
                [
                    str(doc.get("title", "")),
                    str(doc.get("cropName", "")),
                    str(doc.get("varietyName", "")),
                    str(doc.get("districtName", "")),
                    str(doc.get("pickupLocationSummary", "")),
                ]
            ).lower()
            if q not in haystack:
                continue

        farmer_uid = doc["farmerUid"]
        if farmer_uid not in public_profile_cache:
            public_profile_cache[farmer_uid] = read_node(f"/publicProfiles/{farmer_uid}") or {}

        matched.append(sanitize_listing_for_buyer(doc, public_profile_cache[farmer_uid]))

    sort_key = filters.get("sort", "newest")
    if sort_key == "price_asc":
        matched.sort(key=lambda x: x["askingPricePerUnitPaise"])
    elif sort_key == "price_desc":
        matched.sort(key=lambda x: x["askingPricePerUnitPaise"], reverse=True)
    elif sort_key == "quantity_desc":
        matched.sort(key=lambda x: x["availableQuantity"], reverse=True)
    else:
        matched.sort(key=lambda x: x.get("createdAt") or "", reverse=True)

    return matched


def get_discoverable_listing_detail(listing_id: str) -> dict[str, Any] | None:
    """Return a single buyer-safe discoverable listing or None if unavailable/hidden."""
    doc = read_node(f"/listings/{listing_id}")
    if not _is_discoverable(doc, utc_now_iso()):
        return None
    public_profile = read_node(f"/publicProfiles/{doc['farmerUid']}") or {}
    return sanitize_listing_for_buyer(doc, public_profile)

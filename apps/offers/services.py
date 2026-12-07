"""
Offer, Counteroffer, Version History, and Side-by-Side Comparison services.

Follows docs/database/rtdb-schema.md and docs/database/transaction-strategy.md:
- Idempotent offer creation via `/idempotencyKeys/offer_create/{idempotencyKey}`.
- Immutable revision history under `/offerVersions/{offerId}/v{n}`.
- Atomic multi-path index maintenance (`offersByListing`, `offersByBuyer`, `offersByFarmer`).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from django.core.exceptions import PermissionDenied

from apps.accounts.services import _audit_payload
from apps.listings.discovery_services import DISCOVERABLE_STATUSES
from apps.listings.services import (
    assert_can_manage_listing,
    paise_to_rupees_display,
    verify_fpo_operator_for_farmer,
)
from services.firebase.exceptions import FirebaseConflictError, FirebaseValidationError
from services.firebase.rtdb import (
    delete_node,
    generate_id,
    read_node,
    run_transaction,
    update_paths,
    utc_now_iso,
)

from .state_machine import (
    DELIVERY_PREFERENCE_LABELS,
    OFFER_BADGE_META,
    OPEN_OFFER_STATUSES,
    ensure_offer_is_open,
)


def _default_offer_expires_at(now_iso: str) -> str:
    dt = datetime.strptime(now_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(hours=72)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _idempotency_expires_at(now_iso: str) -> str:
    dt = datetime.strptime(now_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _notification_payload(
    recipient_uid: str,
    notification_type: str,
    title: str,
    body: str,
    entity_type: str,
    entity_id: str,
    now_iso: str,
) -> tuple[str, dict[str, Any]]:
    ntf_id = generate_id("ntf")
    return (
        f"notifications/{recipient_uid}/{ntf_id}",
        {
            "schemaVersion": 1,
            "notificationId": ntf_id,
            "recipientUid": recipient_uid,
            "notificationType": notification_type,
            "title": title[:120],
            "body": body[:400],
            "entityType": entity_type,
            "entityId": entity_id,
            "isRead": False,
            "createdAt": now_iso,
            "readAt": None,
        },
    )


def _offer_index_updates(offer_doc: dict[str, Any]) -> dict[str, Any]:
    oid = offer_doc["offerId"]
    return {
        f"offers/{oid}": offer_doc,
        f"indexes/offersByListing/{offer_doc['listingId']}/{oid}": {
            "buyerUid": offer_doc["buyerUid"],
            "offerStatus": offer_doc["offerStatus"],
            "offeredQuantity": offer_doc["offeredQuantity"],
            "offeredPricePerUnitPaise": offer_doc["offeredPricePerUnitPaise"],
            "updatedAt": offer_doc["updatedAt"],
        },
        f"indexes/offersByBuyer/{offer_doc['buyerUid']}/{oid}": {
            "listingId": offer_doc["listingId"],
            "farmerUid": offer_doc["farmerUid"],
            "offerStatus": offer_doc["offerStatus"],
            "offeredPricePerUnitPaise": offer_doc["offeredPricePerUnitPaise"],
            "updatedAt": offer_doc["updatedAt"],
        },
        f"indexes/offersByFarmer/{offer_doc['farmerUid']}/{oid}": {
            "listingId": offer_doc["listingId"],
            "buyerUid": offer_doc["buyerUid"],
            "offerStatus": offer_doc["offerStatus"],
            "offeredPricePerUnitPaise": offer_doc["offeredPricePerUnitPaise"],
            "updatedAt": offer_doc["updatedAt"],
        },
    }


def decorate_offer(offer_doc: dict[str, Any]) -> dict[str, Any]:
    item = dict(offer_doc)
    label, color = OFFER_BADGE_META.get(offer_doc.get("offerStatus", ""), ("Unknown", "secondary"))
    item["statusLabel"] = label
    item["statusColor"] = color
    item["offeredPriceInr"] = paise_to_rupees_display(offer_doc.get("offeredPricePerUnitPaise"))
    item["totalAmountInr"] = paise_to_rupees_display(offer_doc.get("totalOfferAmountPaise"))
    item["deliveryPreferenceLabel"] = DELIVERY_PREFERENCE_LABELS.get(
        offer_doc.get("deliveryPreference", ""), offer_doc.get("deliveryPreference", "")
    )
    return item


def assert_can_view_offer(user, offer_doc: dict[str, Any]) -> None:
    if user.role == "admin":
        return
    if user.role == "buyer" and offer_doc.get("buyerUid") == user.uid:
        return
    if user.role == "farmer" and offer_doc.get("farmerUid") == user.uid:
        return
    if user.role == "fpo_operator":
        listing_doc = read_node(f"/listings/{offer_doc['listingId']}") or {}
        org_id = verify_fpo_operator_for_farmer(user, offer_doc.get("farmerUid", ""))
        if listing_doc.get("orgId") == org_id:
            return
    raise PermissionDenied("You do not have permission to access this offer.")


def _claim_offer_idempotency(key: str, actor_uid: str, now_iso: str) -> dict[str, Any]:
    path = f"/idempotencyKeys/offer_create/{key}"
    state = {"existing": None}

    def _claim(current):
        if current is not None:
            state["existing"] = current
            return current
        return {
            "status": "in_progress",
            "resourceType": None,
            "resourceId": None,
            "actorUid": actor_uid,
            "createdAt": now_iso,
            "expiresAt": _idempotency_expires_at(now_iso),
        }

    run_transaction(path, _claim)
    if state["existing"] is not None:
        existing = state["existing"]
        if existing.get("actorUid") != actor_uid:
            raise FirebaseConflictError("Idempotency key belongs to another user.")
        if existing.get("status") == "completed" and existing.get("resourceId"):
            return {"already_created_id": existing["resourceId"]}
        raise FirebaseConflictError("An identical offer submission is already in progress.")
    return {"already_created_id": None}


def create_offer(buyer_user, validated_data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """
    Create a structured buyer offer with idempotency protection and immutable v1 history.

    Returns `(offer_doc, created_new_bool)`.
    """
    if buyer_user.role != "buyer":
        raise PermissionDenied("Only registered buyers can submit purchase offers.")

    now = utc_now_iso()
    idem_key = validated_data["idempotencyKey"]
    claim = _claim_offer_idempotency(idem_key, buyer_user.uid, now)
    if claim["already_created_id"]:
        existing_offer = read_node(f"/offers/{claim['already_created_id']}")
        if isinstance(existing_offer, dict):
            return existing_offer, False

    try:
        listing_id = validated_data["listingId"]
        listing_doc = read_node(f"/listings/{listing_id}")
        if not isinstance(listing_doc, dict):
            raise FirebaseValidationError("Target produce listing does not exist.")
        if listing_doc.get("listingStatus") not in DISCOVERABLE_STATUSES:
            raise FirebaseValidationError("This listing is no longer open for offers.")
        if listing_doc.get("expiresAt") and str(listing_doc["expiresAt"]) <= now:
            raise FirebaseValidationError("This listing has expired.")
        if listing_doc.get("farmerUid") == buyer_user.uid:
            raise PermissionDenied("You cannot submit an offer on your own listing.")

        offered_qty = int(validated_data["offeredQuantity"])
        available_qty = int(listing_doc.get("availableQuantity", 0))
        if offered_qty > available_qty:
            raise FirebaseValidationError(
                f"Offered quantity ({offered_qty}) exceeds listing available quantity ({available_qty} {listing_doc['unitCode']})."
            )

        price_paise = int(validated_data["offeredPricePerUnitPaise"])
        total_paise = offered_qty * price_paise
        offer_id = generate_id("off")
        expires_at = validated_data.get("expiresAt") or _default_offer_expires_at(now)
        buyer_notes = validated_data.get("buyerNotes") or None

        offer_doc = {
            "schemaVersion": 1,
            "offerId": offer_id,
            "listingId": listing_id,
            "farmerUid": listing_doc["farmerUid"],
            "buyerUid": buyer_user.uid,
            "cropId": listing_doc["cropId"],
            "cropName": listing_doc["cropName"],
            "listingTitle": listing_doc["title"],
            "currentVersion": 1,
            "offeredQuantity": offered_qty,
            "unitId": listing_doc["unitId"],
            "unitCode": listing_doc["unitCode"],
            "offeredPricePerUnitPaise": price_paise,
            "totalOfferAmountPaise": total_paise,
            "currency": "INR",
            "deliveryPreference": validated_data["deliveryPreference"],
            "proposedPickupDate": validated_data["proposedPickupDate"].strftime("%Y-%m-%d"),
            "buyerNotes": buyer_notes,
            "offerStatus": "pending",
            "acceptedOrderId": None,
            "acceptedAt": None,
            "idempotencyKey": idem_key,
            "expiresAt": expires_at,
            "createdAt": now,
            "updatedAt": now,
        }

        version_doc = {
            "schemaVersion": 1,
            "offerId": offer_id,
            "versionNumber": 1,
            "actorUid": buyer_user.uid,
            "actorRole": "buyer",
            "action": "created",
            "offeredQuantity": offered_qty,
            "unitId": listing_doc["unitId"],
            "unitCode": listing_doc["unitCode"],
            "offeredPricePerUnitPaise": price_paise,
            "totalOfferAmountPaise": total_paise,
            "currency": "INR",
            "notes": buyer_notes or "Initial offer submitted.",
            "createdAt": now,
        }

        ntf_path, ntf_doc = _notification_payload(
            recipient_uid=listing_doc["farmerUid"],
            notification_type="offer_received",
            title=f"New offer on {listing_doc['cropName']}",
            body=f"Offer of INR {paise_to_rupees_display(price_paise)}/{listing_doc['unitCode']} for {offered_qty} {listing_doc['unitCode']}.",
            entity_type="offer",
            entity_id=offer_id,
            now_iso=now,
        )
        audit_path, audit_doc = _audit_payload(
            actor_uid=buyer_user.uid,
            actor_role=buyer_user.role,
            action="offer.created",
            target_entity="offer",
            target_id=offer_id,
            summary=f"Buyer submitted offer {offer_id} on listing {listing_id} for {offered_qty} {listing_doc['unitCode']}.",
            now_iso=now,
        )

        new_active_count = int(listing_doc.get("activeOfferCount", 0)) + 1
        updates = _offer_index_updates(offer_doc)
        updates[f"offerVersions/{offer_id}/v1"] = version_doc
        updates[f"listings/{listing_id}/activeOfferCount"] = new_active_count
        updates[f"listings/{listing_id}/updatedAt"] = now
        updates[ntf_path] = ntf_doc
        updates[audit_path] = audit_doc
        updates[f"idempotencyKeys/offer_create/{idem_key}"] = {
            "status": "completed",
            "resourceType": "offer",
            "resourceId": offer_id,
            "actorUid": buyer_user.uid,
            "createdAt": now,
            "expiresAt": _idempotency_expires_at(now),
        }
        update_paths(updates)
        return offer_doc, True
    except Exception:
        # Release failed idempotency lock so user can correct input and retry cleanly.
        delete_node(f"/idempotencyKeys/offer_create/{idem_key}")
        raise


def get_offer_with_versions(user, offer_id: str) -> dict[str, Any] | None:
    offer_doc = read_node(f"/offers/{offer_id}")
    if not isinstance(offer_doc, dict):
        return None
    assert_can_view_offer(user, offer_doc)

    versions_map = read_node(f"/offerVersions/{offer_id}") or {}
    versions = [v for v in versions_map.values() if isinstance(v, dict)] if isinstance(versions_map, dict) else []
    versions.sort(key=lambda item: int(item.get("versionNumber", 0)))
    for v in versions:
        v["priceInr"] = paise_to_rupees_display(v.get("offeredPricePerUnitPaise"))
        v["totalInr"] = paise_to_rupees_display(v.get("totalOfferAmountPaise"))

    buyer_pub = read_node(f"/publicProfiles/{offer_doc['buyerUid']}") or {}
    farmer_pub = read_node(f"/publicProfiles/{offer_doc['farmerUid']}") or {}

    return {
        "offer": decorate_offer(offer_doc),
        "versions": versions,
        "buyerPublicProfile": {
            "displayName": buyer_pub.get("displayName") or "Verified Buyer",
            "districtName": buyer_pub.get("districtName") or "",
            "stateName": buyer_pub.get("stateName") or "",
            "verificationBadge": buyer_pub.get("verificationBadge") or "unverified",
        },
        "farmerPublicProfile": {
            "displayName": farmer_pub.get("displayName") or "Verified Seller",
            "districtName": farmer_pub.get("districtName") or "",
            "stateName": farmer_pub.get("stateName") or "",
            "verificationBadge": farmer_pub.get("verificationBadge") or "unverified",
        },
    }


def list_offers_for_user(user) -> list[dict[str, Any]]:
    """Query offers scoped to buyer, farmer, FPO operator, or admin via secondary indexes."""
    if user.role == "buyer":
        idx = read_node(f"/indexes/offersByBuyer/{user.uid}") or {}
        offer_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "farmer":
        idx = read_node(f"/indexes/offersByFarmer/{user.uid}") or {}
        offer_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "fpo_operator":
        org_id = user.org_id or (read_node(f"/users/{user.uid}") or {}).get("orgId")
        if not org_id:
            return []
        org_listings = read_node(f"/indexes/listingsByOrg/{org_id}") or {}
        offer_ids = []
        if isinstance(org_listings, dict):
            for lid in org_listings.keys():
                l_offers = read_node(f"/indexes/offersByListing/{lid}") or {}
                if isinstance(l_offers, dict):
                    offer_ids.extend(l_offers.keys())
    elif user.role == "admin":
        all_offers = read_node("/offers") or {}
        items = [decorate_offer(v) for v in all_offers.values() if isinstance(v, dict)] if isinstance(all_offers, dict) else []
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items
    else:
        raise PermissionDenied("Your role cannot list offers.")

    offers = []
    for oid in offer_ids:
        doc = read_node(f"/offers/{oid}")
        if isinstance(doc, dict):
            if user.role == "fpo_operator":
                try:
                    assert_can_view_offer(user, doc)
                except PermissionDenied:
                    continue
            offers.append(decorate_offer(doc))
    offers.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return offers


def counter_offer(actor_user, offer_id: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Create a new immutable version in `/offerVersions/{offerId}` and update offer terms."""
    offer_doc = read_node(f"/offers/{offer_id}")
    if not isinstance(offer_doc, dict):
        raise FirebaseValidationError("Offer not found.")
    assert_can_view_offer(actor_user, offer_doc)

    if actor_user.role not in ("buyer", "farmer", "fpo_operator"):
        raise PermissionDenied("Your role cannot submit a counteroffer.")

    now = utc_now_iso()
    ensure_offer_is_open(offer_doc, now)

    listing_doc = read_node(f"/listings/{offer_doc['listingId']}")
    if not isinstance(listing_doc, dict) or listing_doc.get("listingStatus") not in DISCOVERABLE_STATUSES:
        raise FirebaseValidationError("Target listing is no longer open for negotiation.")

    new_qty = int(validated_data["offeredQuantity"])
    available_qty = int(listing_doc.get("availableQuantity", 0))
    if new_qty > available_qty:
        raise FirebaseValidationError(
            f"Counteroffer quantity ({new_qty}) exceeds listing available quantity ({available_qty} {listing_doc['unitCode']})."
        )

    new_price = int(validated_data["offeredPricePerUnitPaise"])
    new_total = new_qty * new_price
    next_version = int(offer_doc.get("currentVersion", 1)) + 1
    notes = validated_data.get("notes") or f"Counteroffer at INR {paise_to_rupees_display(new_price)}/{offer_doc['unitCode']} for {new_qty} {offer_doc['unitCode']}."

    updated_offer = dict(offer_doc)
    updated_offer.update(
        {
            "currentVersion": next_version,
            "offeredQuantity": new_qty,
            "offeredPricePerUnitPaise": new_price,
            "totalOfferAmountPaise": new_total,
            "offerStatus": "countered",
            "updatedAt": now,
        }
    )

    version_doc = {
        "schemaVersion": 1,
        "offerId": offer_id,
        "versionNumber": next_version,
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role,
        "action": "countered",
        "offeredQuantity": new_qty,
        "unitId": offer_doc["unitId"],
        "unitCode": offer_doc["unitCode"],
        "offeredPricePerUnitPaise": new_price,
        "totalOfferAmountPaise": new_total,
        "currency": "INR",
        "notes": notes,
        "createdAt": now,
    }

    recipient_uid = offer_doc["farmerUid"] if actor_user.role == "buyer" else offer_doc["buyerUid"]
    ntf_path, ntf_doc = _notification_payload(
        recipient_uid=recipient_uid,
        notification_type="offer_countered",
        title=f"Counteroffer on {offer_doc['cropName']}",
        body=f"New counter terms: INR {paise_to_rupees_display(new_price)}/{offer_doc['unitCode']} for {new_qty} {offer_doc['unitCode']}.",
        entity_type="offer",
        entity_id=offer_id,
        now_iso=now,
    )
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="offer.countered",
        target_entity="offer",
        target_id=offer_id,
        summary=f"Counteroffer v{next_version} submitted on {offer_id}.",
        now_iso=now,
    )

    updates = _offer_index_updates(updated_offer)
    updates[f"offerVersions/{offer_id}/v{next_version}"] = version_doc
    updates[ntf_path] = ntf_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_offer(updated_offer)


def reject_offer(actor_user, offer_id: str, notes: str = "") -> dict[str, Any]:
    """Allow listing owner farmer or authorised FPO operator to reject an open offer."""
    offer_doc = read_node(f"/offers/{offer_id}")
    if not isinstance(offer_doc, dict):
        raise FirebaseValidationError("Offer not found.")
    if actor_user.role not in ("farmer", "fpo_operator", "admin"):
        raise PermissionDenied("Only the farmer or authorised FPO operator can reject an offer.")
    assert_can_view_offer(actor_user, offer_doc)

    now = utc_now_iso()
    ensure_offer_is_open(offer_doc, now)

    next_version = int(offer_doc.get("currentVersion", 1)) + 1
    updated_offer = dict(offer_doc)
    updated_offer.update(
        {
            "currentVersion": next_version,
            "offerStatus": "rejected",
            "updatedAt": now,
        }
    )
    version_doc = {
        "schemaVersion": 1,
        "offerId": offer_id,
        "versionNumber": next_version,
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role if actor_user.role != "admin" else "farmer",
        "action": "rejected",
        "offeredQuantity": offer_doc["offeredQuantity"],
        "unitId": offer_doc["unitId"],
        "unitCode": offer_doc["unitCode"],
        "offeredPricePerUnitPaise": offer_doc["offeredPricePerUnitPaise"],
        "totalOfferAmountPaise": offer_doc["totalOfferAmountPaise"],
        "currency": "INR",
        "notes": notes or "Offer declined by seller.",
        "createdAt": now,
    }

    listing_doc = read_node(f"/listings/{offer_doc['listingId']}") or {}
    new_active_count = max(0, int(listing_doc.get("activeOfferCount", 1)) - 1)
    ntf_path, ntf_doc = _notification_payload(
        recipient_uid=offer_doc["buyerUid"],
        notification_type="offer_rejected",
        title=f"Offer declined on {offer_doc['cropName']}",
        body=notes or "The seller declined your offer.",
        entity_type="offer",
        entity_id=offer_id,
        now_iso=now,
    )
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="offer.rejected",
        target_entity="offer",
        target_id=offer_id,
        summary=f"Offer {offer_id} rejected (v{next_version}).",
        now_iso=now,
    )

    updates = _offer_index_updates(updated_offer)
    updates[f"offerVersions/{offer_id}/v{next_version}"] = version_doc
    updates[f"listings/{offer_doc['listingId']}/activeOfferCount"] = new_active_count
    updates[f"listings/{offer_doc['listingId']}/updatedAt"] = now
    updates[ntf_path] = ntf_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_offer(updated_offer)


def withdraw_offer(buyer_user, offer_id: str, notes: str = "") -> dict[str, Any]:
    """Allow the submitting buyer to withdraw an open offer."""
    offer_doc = read_node(f"/offers/{offer_id}")
    if not isinstance(offer_doc, dict):
        raise FirebaseValidationError("Offer not found.")
    if buyer_user.role != "buyer" or offer_doc.get("buyerUid") != buyer_user.uid:
        raise PermissionDenied("Only the buyer who submitted this offer can withdraw it.")

    now = utc_now_iso()
    ensure_offer_is_open(offer_doc, now)

    next_version = int(offer_doc.get("currentVersion", 1)) + 1
    updated_offer = dict(offer_doc)
    updated_offer.update(
        {
            "currentVersion": next_version,
            "offerStatus": "withdrawn",
            "updatedAt": now,
        }
    )
    version_doc = {
        "schemaVersion": 1,
        "offerId": offer_id,
        "versionNumber": next_version,
        "actorUid": buyer_user.uid,
        "actorRole": "buyer",
        "action": "withdrawn",
        "offeredQuantity": offer_doc["offeredQuantity"],
        "unitId": offer_doc["unitId"],
        "unitCode": offer_doc["unitCode"],
        "offeredPricePerUnitPaise": offer_doc["offeredPricePerUnitPaise"],
        "totalOfferAmountPaise": offer_doc["totalOfferAmountPaise"],
        "currency": "INR",
        "notes": notes or "Offer withdrawn by buyer.",
        "createdAt": now,
    }

    listing_doc = read_node(f"/listings/{offer_doc['listingId']}") or {}
    new_active_count = max(0, int(listing_doc.get("activeOfferCount", 1)) - 1)
    audit_path, audit_doc = _audit_payload(
        actor_uid=buyer_user.uid,
        actor_role=buyer_user.role,
        action="offer.withdrawn",
        target_entity="offer",
        target_id=offer_id,
        summary=f"Buyer withdrew offer {offer_id} (v{next_version}).",
        now_iso=now,
    )

    updates = _offer_index_updates(updated_offer)
    updates[f"offerVersions/{offer_id}/v{next_version}"] = version_doc
    updates[f"listings/{offer_doc['listingId']}/activeOfferCount"] = new_active_count
    updates[f"listings/{offer_doc['listingId']}/updatedAt"] = now
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_offer(updated_offer)


def compare_offers_for_listing(user, listing_id: str) -> dict[str, Any] | None:
    """Return all offers on `listing_id` enriched for side-by-side seller comparison."""
    listing_doc = read_node(f"/listings/{listing_id}")
    if not isinstance(listing_doc, dict):
        return None
    assert_can_manage_listing(user, listing_doc)

    idx = read_node(f"/indexes/offersByListing/{listing_id}") or {}
    offer_ids = list(idx.keys()) if isinstance(idx, dict) else []
    asking_paise = int(listing_doc.get("askingPricePerUnitPaise", 0))

    raw_offers = []
    for oid in offer_ids:
        doc = read_node(f"/offers/{oid}")
        if isinstance(doc, dict):
            raw_offers.append(doc)

    open_prices = [
        int(o["offeredPricePerUnitPaise"])
        for o in raw_offers
        if o.get("offerStatus") in OPEN_OFFER_STATUSES
    ]
    best_open_price = max(open_prices) if open_prices else None

    buyer_cache: dict[str, dict[str, Any]] = {}
    compared = []
    for doc in raw_offers:
        buyer_uid = doc["buyerUid"]
        if buyer_uid not in buyer_cache:
            buyer_cache[buyer_uid] = read_node(f"/publicProfiles/{buyer_uid}") or {}
        b_pub = buyer_cache[buyer_uid]

        item = decorate_offer(doc)
        delta_paise = int(doc["offeredPricePerUnitPaise"]) - asking_paise
        item["priceDeltaPaise"] = delta_paise
        item["priceDeltaInr"] = paise_to_rupees_display(abs(delta_paise))
        item["priceDeltaSign"] = "+" if delta_paise >= 0 else "-"
        item["isBestOpenPrice"] = bool(
            best_open_price is not None
            and doc.get("offerStatus") in OPEN_OFFER_STATUSES
            and int(doc["offeredPricePerUnitPaise"]) == best_open_price
        )
        item["buyerPublicProfile"] = {
            "displayName": b_pub.get("displayName") or "Verified Buyer",
            "districtName": b_pub.get("districtName") or "",
            "stateName": b_pub.get("stateName") or "",
            "verificationBadge": b_pub.get("verificationBadge") or "unverified",
            "completedOrdersCount": int(b_pub.get("completedOrdersCount") or 0),
        }
        compared.append(item)

    compared.sort(
        key=lambda x: (
            0 if x["offerStatus"] in OPEN_OFFER_STATUSES else 1,
            -int(x["offeredPricePerUnitPaise"]),
        )
    )

    listing_summary = dict(listing_doc)
    listing_summary["askingPriceInr"] = paise_to_rupees_display(asking_paise)
    return {
        "listing": listing_summary,
        "offers": compared,
        "openCount": sum(1 for o in compared if o["offerStatus"] in OPEN_OFFER_STATUSES),
    }

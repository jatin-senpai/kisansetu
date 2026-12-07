"""
Order Creation, Atomic Quantity Reservation, Cancellation, Completion, and
Off-Platform Payment Recording services.

Strictly follows docs/database/transaction-strategy.md:
- Idempotency locks via RTDB `run_transaction()` on `/idempotencyKeys/{scope}/{key}`.
- Optimistic Compare-And-Swap reservation on `/listings/{listingId}` preventing overselling.
- Immutable `acceptedOfferSnapshot` preserved inside `/orders/{orderId}`.
- Atomic multi-path index updates across listings, offers, orders, events, and payments.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from django.core.exceptions import PermissionDenied

from apps.accounts.services import _audit_payload
from apps.listings.services import (
    assert_can_manage_listing,
    paise_to_rupees_display,
    verify_fpo_operator_for_farmer,
)
from apps.offers.services import _notification_payload, _offer_index_updates
from apps.offers.state_machine import DELIVERY_PREFERENCE_LABELS, OPEN_OFFER_STATUSES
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
    ORDER_BADGE_META,
    PAYMENT_BADGE_META,
    ensure_order_cancellable,
    ensure_order_completable,
)


def _idempotency_expires_at(now_iso: str) -> str:
    dt = datetime.strptime(now_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")


def decorate_order(order_doc: dict[str, Any]) -> dict[str, Any]:
    item = dict(order_doc)
    o_label, o_color = ORDER_BADGE_META.get(order_doc.get("orderStatus", ""), ("Unknown", "secondary"))
    p_label, p_color = PAYMENT_BADGE_META.get(order_doc.get("paymentStatus", ""), ("Unknown", "secondary"))
    item["orderStatusLabel"] = o_label
    item["orderStatusColor"] = o_color
    item["paymentStatusLabel"] = p_label
    item["paymentStatusColor"] = p_color
    item["agreedPriceInr"] = paise_to_rupees_display(order_doc.get("agreedPricePerUnitPaise"))
    item["totalAmountInr"] = paise_to_rupees_display(order_doc.get("totalOrderAmountPaise"))
    total_paise = int(order_doc.get("totalOrderAmountPaise") or 0)
    item["totalAmountRawInr"] = f"{total_paise // 100}.{total_paise % 100:02d}" if total_paise % 100 else f"{total_paise // 100}"
    item["deliveryPreferenceLabel"] = DELIVERY_PREFERENCE_LABELS.get(
        order_doc.get("deliveryPreference", ""), order_doc.get("deliveryPreference", "")
    )
    return item


def decorate_payment(pay_doc: dict[str, Any]) -> dict[str, Any]:
    item = dict(pay_doc)
    p_label, p_color = PAYMENT_BADGE_META.get(pay_doc.get("paymentStatus", ""), ("Unknown", "secondary"))
    item["statusLabel"] = p_label
    item["statusColor"] = p_color
    item["amountInr"] = paise_to_rupees_display(pay_doc.get("amountPaise"))
    return item


def _order_index_updates(order_doc: dict[str, Any]) -> dict[str, Any]:
    oid = order_doc["orderId"]
    return {
        f"orders/{oid}": order_doc,
        f"indexes/ordersByFarmer/{order_doc['farmerUid']}/{oid}": {
            "orderStatus": order_doc["orderStatus"],
            "paymentStatus": order_doc["paymentStatus"],
            "buyerUid": order_doc["buyerUid"],
            "totalOrderAmountPaise": order_doc["totalOrderAmountPaise"],
            "createdAt": order_doc["createdAt"],
        },
        f"indexes/ordersByBuyer/{order_doc['buyerUid']}/{oid}": {
            "orderStatus": order_doc["orderStatus"],
            "paymentStatus": order_doc["paymentStatus"],
            "farmerUid": order_doc["farmerUid"],
            "totalOrderAmountPaise": order_doc["totalOrderAmountPaise"],
            "createdAt": order_doc["createdAt"],
        },
    }


def _claim_idempotency(scope: str, key: str, actor_uid: str, now_iso: str) -> dict[str, Any]:
    path = f"/idempotencyKeys/{scope}/{key}"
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
        raise FirebaseConflictError("An identical request is already in progress.")
    return {"already_created_id": None}


def assert_can_view_order(user, order_doc: dict[str, Any]) -> None:
    if user.role == "admin":
        return
    if user.role == "farmer" and order_doc.get("farmerUid") == user.uid:
        return
    if user.role == "buyer" and order_doc.get("buyerUid") == user.uid:
        return
    if user.role == "fpo_operator":
        org_id = verify_fpo_operator_for_farmer(user, order_doc.get("farmerUid", ""))
        if order_doc.get("orgId") == org_id:
            return
    raise PermissionDenied("You do not have permission to access this order.")


def accept_offer_and_create_order(
    actor_user,
    offer_id: str,
    validated_data: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """
    Atomically accept an offer, reserve listing quantity, and create an immutable Order.

    Returns `(decorated_order_dict, created_new_bool)`.
    """
    if actor_user.role not in ("farmer", "fpo_operator", "admin"):
        raise PermissionDenied("Only the seller farmer, authorised FPO operator, or admin can accept offers.")

    now = utc_now_iso()
    idem_key = validated_data["idempotencyKey"]

    # Step 1: Claim idempotency key atomically
    claim = _claim_idempotency("offer_accept", idem_key, actor_user.uid, now)
    if claim["already_created_id"]:
        existing_order = read_node(f"/orders/{claim['already_created_id']}")
        if isinstance(existing_order, dict):
            return decorate_order(existing_order), False

    # Pre-check existence and seller/FPO ownership before locking
    pre_offer = read_node(f"/offers/{offer_id}")
    if not isinstance(pre_offer, dict):
        delete_node(f"/idempotencyKeys/offer_accept/{idem_key}")
        raise FirebaseValidationError("Offer not found.")

    listing_id = pre_offer["listingId"]
    pre_listing = read_node(f"/listings/{listing_id}")
    if not isinstance(pre_listing, dict):
        delete_node(f"/idempotencyKeys/offer_accept/{idem_key}")
        raise FirebaseValidationError("Associated produce listing was not found.")

    try:
        assert_can_manage_listing(actor_user, pre_listing)
    except Exception:
        delete_node(f"/idempotencyKeys/offer_accept/{idem_key}")
        raise

    # Step 2: Atomically lock offer in transaction so same offer cannot be accepted twice concurrently
    offer_lock_state: dict[str, Any] = {"previous_status": None, "locked_offer": None}

    def _lock_offer(current):
        if not isinstance(current, dict):
            raise FirebaseValidationError("Offer not found.")
        status_val = current.get("offerStatus")
        if status_val == "accepting":
            raise FirebaseConflictError("Offer acceptance is already in progress.")
        if status_val not in OPEN_OFFER_STATUSES:
            raise FirebaseConflictError(f"Offer cannot be accepted while its status is '{status_val}'.")
        expires_at = current.get("expiresAt")
        if expires_at and str(expires_at) <= now:
            raise FirebaseValidationError("This offer has expired and cannot be accepted.")

        offer_lock_state["previous_status"] = status_val
        updated = dict(current)
        updated["offerStatus"] = "accepting"
        offer_lock_state["locked_offer"] = updated
        return updated

    try:
        run_transaction(f"/offers/{offer_id}", _lock_offer)
    except Exception:
        delete_node(f"/idempotencyKeys/offer_accept/{idem_key}")
        raise

    locked_offer = offer_lock_state["locked_offer"]
    prev_offer_status = offer_lock_state["previous_status"]
    qty_to_reserve = int(locked_offer["offeredQuantity"])

    # Step 3: Atomically reserve listing quantity (prevents concurrent buyer overselling!)
    listing_tx_state: dict[str, Any] = {"updated_listing": None}

    def _reserve_listing(current):
        if not isinstance(current, dict):
            raise FirebaseValidationError("Listing not found.")
        if current.get("listingStatus") not in ("active", "partially_sold"):
            raise FirebaseConflictError(
                f"Listing is no longer open for orders (status: '{current.get('listingStatus')}')."
            )
        available = int(current.get("availableQuantity", 0))
        if available < qty_to_reserve:
            raise FirebaseConflictError(
                f"Insufficient quantity remaining: {available} {current.get('unitCode', '')} available, {qty_to_reserve} requested."
            )

        new_available = available - qty_to_reserve
        new_reserved = int(current.get("reservedQuantity", 0)) + qty_to_reserve
        new_status = "sold" if new_available == 0 else "partially_sold"
        new_active_offers = max(0, int(current.get("activeOfferCount", 1)) - 1)

        updated = dict(current)
        updated.update(
            {
                "availableQuantity": new_available,
                "reservedQuantity": new_reserved,
                "listingStatus": new_status,
                "cropStatusKey": f"{current['cropId']}#{new_status}",
                "districtStatusKey": f"{current['stateCode']}_{current['districtSlug']}#{new_status}",
                "activeOfferCount": new_active_offers,
                "updatedAt": now,
            }
        )
        listing_tx_state["updated_listing"] = updated
        return updated

    try:
        run_transaction(f"/listings/{listing_id}", _reserve_listing)
    except Exception:
        # Compensate Step 2: revert temporary lock and release idempotency key
        def _revert_offer(current):
            if isinstance(current, dict) and current.get("offerStatus") == "accepting":
                reverted = dict(current)
                reverted["offerStatus"] = prev_offer_status
                return reverted
            return current

        run_transaction(f"/offers/{offer_id}", _revert_offer)
        delete_node(f"/idempotencyKeys/offer_accept/{idem_key}")
        raise

    updated_listing = listing_tx_state["updated_listing"]

    # Step 4: Build immutable Order + Snapshot + Multi-Path Atomic Update
    order_id = generate_id("ord")
    next_offer_version = int(locked_offer.get("currentVersion", 1)) + 1
    agreed_price = int(locked_offer["offeredPricePerUnitPaise"])
    total_amount = qty_to_reserve * agreed_price

    buyer_profile = read_node(f"/buyerProfiles/{locked_offer['buyerUid']}") or {}
    buyer_user = read_node(f"/users/{locked_offer['buyerUid']}") or {}
    dest_summary = (validated_data.get("deliveryDestinationSummary") or "").strip()
    if not dest_summary:
        b_name = buyer_profile.get("businessName") or buyer_user.get("fullName") or "Buyer Location"
        b_dist = buyer_profile.get("registeredDistrictName") or buyer_user.get("districtName") or ""
        dest_summary = f"{b_name} ({b_dist})"[:180]

    accepted_offer_snapshot = {
        "offerId": offer_id,
        "acceptedVersion": next_offer_version,
        "cropId": updated_listing["cropId"],
        "cropName": updated_listing["cropName"],
        "varietyId": updated_listing["varietyId"],
        "varietyName": updated_listing["varietyName"],
        "gradeId": updated_listing["gradeId"],
        "gradeCode": updated_listing["gradeCode"],
        "quantity": qty_to_reserve,
        "unitId": updated_listing["unitId"],
        "unitCode": updated_listing["unitCode"],
        "agreedPricePerUnitPaise": agreed_price,
        "totalOrderAmountPaise": total_amount,
        "currency": "INR",
        "proposedPickupDate": locked_offer["proposedPickupDate"],
        "acceptedAt": now,
    }

    order_doc = {
        "schemaVersion": 1,
        "orderId": order_id,
        "listingId": listing_id,
        "offerId": offer_id,
        "farmerUid": updated_listing["farmerUid"],
        "buyerUid": locked_offer["buyerUid"],
        "orgId": updated_listing.get("orgId"),
        "quantity": qty_to_reserve,
        "unitId": updated_listing["unitId"],
        "unitCode": updated_listing["unitCode"],
        "agreedPricePerUnitPaise": agreed_price,
        "totalOrderAmountPaise": total_amount,
        "currency": "INR",
        "orderStatus": "confirmed",
        "paymentStatus": "unpaid",
        "deliveryPreference": locked_offer["deliveryPreference"],
        "pickupLocationSummary": updated_listing["pickupLocationSummary"],
        "deliveryDestinationSummary": dest_summary,
        "acceptedOfferSnapshot": accepted_offer_snapshot,
        "idempotencyKey": idem_key,
        "createdAt": now,
        "updatedAt": now,
    }

    accepted_offer = dict(locked_offer)
    accepted_offer.update(
        {
            "currentVersion": next_offer_version,
            "offerStatus": "accepted",
            "acceptedOrderId": order_id,
            "acceptedAt": now,
            "updatedAt": now,
        }
    )

    version_doc = {
        "schemaVersion": 1,
        "offerId": offer_id,
        "versionNumber": next_offer_version,
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role if actor_user.role != "admin" else "farmer",
        "action": "accepted",
        "offeredQuantity": qty_to_reserve,
        "unitId": updated_listing["unitId"],
        "unitCode": updated_listing["unitCode"],
        "offeredPricePerUnitPaise": agreed_price,
        "totalOfferAmountPaise": total_amount,
        "currency": "INR",
        "notes": f"Offer accepted; {qty_to_reserve} {updated_listing['unitCode']} reserved and order {order_id} created.",
        "createdAt": now,
    }

    event_id = generate_id("oev")
    event_doc = {
        "schemaVersion": 1,
        "eventId": event_id,
        "orderId": order_id,
        "eventType": "order_created",
        "previousStatus": None,
        "newStatus": "confirmed",
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role,
        "summary": f"Seller accepted offer {offer_id}; {qty_to_reserve} {updated_listing['unitCode']} reserved from listing {listing_id}.",
        "createdAt": now,
    }

    ntf_path, ntf_doc = _notification_payload(
        recipient_uid=locked_offer["buyerUid"],
        notification_type="offer_accepted",
        title=f"Your offer on {updated_listing['cropName']} was accepted",
        body=f"Order {order_id} confirmed for {qty_to_reserve} {updated_listing['unitCode']} at INR {paise_to_rupees_display(agreed_price)}/{updated_listing['unitCode']}.",
        entity_type="order",
        entity_id=order_id,
        now_iso=now,
    )
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="offer.accepted",
        target_entity="order",
        target_id=order_id,
        summary=f"Accepted offer {offer_id}, reserved {qty_to_reserve} {updated_listing['unitCode']}, created order {order_id}.",
        now_iso=now,
    )

    updates = {}
    updates.update(_offer_index_updates(accepted_offer))
    updates.update(_order_index_updates(order_doc))
    updates[f"offerVersions/{offer_id}/v{next_offer_version}"] = version_doc
    updates[f"orderEvents/{order_id}/{event_id}"] = event_doc

    # Update listing secondary index summaries to reflect new availableQuantity & status
    district_key = f"{updated_listing['stateCode']}_{updated_listing['districtSlug']}"
    updates[f"indexes/listingsByFarmer/{updated_listing['farmerUid']}/{listing_id}/listingStatus"] = updated_listing["listingStatus"]
    updates[f"indexes/listingsByFarmer/{updated_listing['farmerUid']}/{listing_id}/availableQuantity"] = updated_listing["availableQuantity"]
    updates[f"indexes/listingsByFarmer/{updated_listing['farmerUid']}/{listing_id}/updatedAt"] = now

    updates[f"indexes/listingsByCrop/{updated_listing['cropId']}/{listing_id}/listingStatus"] = updated_listing["listingStatus"]
    updates[f"indexes/listingsByCrop/{updated_listing['cropId']}/{listing_id}/availableQuantity"] = updated_listing["availableQuantity"]

    updates[f"indexes/listingsByDistrict/{district_key}/{listing_id}/listingStatus"] = updated_listing["listingStatus"]
    updates[f"indexes/listingsByDistrict/{district_key}/{listing_id}/availableQuantity"] = updated_listing["availableQuantity"]

    if updated_listing.get("orgId"):
        updates[f"indexes/listingsByOrg/{updated_listing['orgId']}/{listing_id}/listingStatus"] = updated_listing["listingStatus"]
        updates[f"indexes/listingsByOrg/{updated_listing['orgId']}/{listing_id}/availableQuantity"] = updated_listing["availableQuantity"]
        updates[f"indexes/listingsByOrg/{updated_listing['orgId']}/{listing_id}/updatedAt"] = now

    updates[ntf_path] = ntf_doc
    updates[audit_path] = audit_doc
    updates[f"idempotencyKeys/offer_accept/{idem_key}"] = {
        "status": "completed",
        "resourceType": "order",
        "resourceId": order_id,
        "actorUid": actor_user.uid,
        "createdAt": now,
        "expiresAt": _idempotency_expires_at(now),
    }

    update_paths(updates)
    return decorate_order(order_doc), True


def list_orders_for_user(user) -> list[dict[str, Any]]:
    """List orders scoped to farmer, buyer, FPO operator, or admin via secondary indexes."""
    if user.role == "farmer":
        idx = read_node(f"/indexes/ordersByFarmer/{user.uid}") or {}
        order_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "buyer":
        idx = read_node(f"/indexes/ordersByBuyer/{user.uid}") or {}
        order_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "fpo_operator":
        org_id = user.org_id or (read_node(f"/users/{user.uid}") or {}).get("orgId")
        if not org_id:
            return []
        org_listings = read_node(f"/indexes/listingsByOrg/{org_id}") or {}
        all_orders = read_node("/orders") or {}
        order_ids = [
            oid
            for oid, doc in all_orders.items()
            if isinstance(doc, dict)
            and doc.get("orgId") == org_id
            and (not org_listings or doc.get("listingId") in org_listings)
        ] if isinstance(all_orders, dict) else []
    elif user.role == "admin":
        all_orders = read_node("/orders") or {}
        items = [decorate_order(v) for v in all_orders.values() if isinstance(v, dict)] if isinstance(all_orders, dict) else []
        items.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
        return items
    else:
        raise PermissionDenied("Your role cannot list orders here.")

    results = []
    for oid in order_ids:
        doc = read_node(f"/orders/{oid}")
        if isinstance(doc, dict):
            if user.role == "fpo_operator":
                try:
                    assert_can_view_order(user, doc)
                except PermissionDenied:
                    continue
            results.append(decorate_order(doc))
    results.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    return results


def get_order_detail_bundle(user, order_id: str) -> dict[str, Any] | None:
    """Load order, append-only orderEvents timeline, paymentRecords, and counterparty summaries."""
    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        return None
    assert_can_view_order(user, order_doc)

    events_map = read_node(f"/orderEvents/{order_id}") or {}
    events = [v for v in events_map.values() if isinstance(v, dict)] if isinstance(events_map, dict) else []
    events.sort(key=lambda x: x.get("createdAt", ""))

    pay_idx = read_node(f"/indexes/paymentsByOrder/{order_id}") or {}
    payments = []
    if isinstance(pay_idx, dict):
        for pid in pay_idx.keys():
            pdoc = read_node(f"/paymentRecords/{pid}")
            if isinstance(pdoc, dict):
                payments.append(decorate_payment(pdoc))
    payments.sort(key=lambda x: x.get("createdAt", ""), reverse=True)

    farmer_pub = read_node(f"/publicProfiles/{order_doc['farmerUid']}") or {}
    buyer_pub = read_node(f"/publicProfiles/{order_doc['buyerUid']}") or {}

    return {
        "order": decorate_order(order_doc),
        "events": events,
        "payments": payments,
        "farmerPublicProfile": farmer_pub,
        "buyerPublicProfile": buyer_pub,
    }


def cancel_order(actor_user, order_id: str, reason: str = "") -> dict[str, Any]:
    """Cancel a pre-dispatch order safely and restore reserved quantity to the listing."""
    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        raise FirebaseValidationError("Order not found.")
    assert_can_view_order(actor_user, order_doc)

    now = utc_now_iso()
    tx_state: dict[str, Any] = {"prev_status": None, "updated_order": None}

    def _cancel_tx(current):
        if not isinstance(current, dict):
            raise FirebaseValidationError("Order not found.")
        prev = current.get("orderStatus", "")
        ensure_order_cancellable(prev)
        tx_state["prev_status"] = prev
        updated = dict(current)
        updated["orderStatus"] = "cancelled"
        updated["updatedAt"] = now
        tx_state["updated_order"] = updated
        return updated

    run_transaction(f"/orders/{order_id}", _cancel_tx)
    updated_order = tx_state["updated_order"]
    qty_to_restore = int(updated_order["quantity"])
    listing_id = updated_order["listingId"]

    listing_tx_state: dict[str, Any] = {"updated_listing": None}

    def _restore_listing(current):
        if not isinstance(current, dict):
            return current
        new_available = int(current.get("availableQuantity", 0)) + qty_to_restore
        new_reserved = max(0, int(current.get("reservedQuantity", 0)) - qty_to_restore)
        cur_status = current.get("listingStatus", "active")
        if cur_status in ("sold", "partially_sold"):
            new_status = "partially_sold" if new_reserved > 0 else "active"
        else:
            new_status = cur_status
        updated = dict(current)
        updated.update(
            {
                "availableQuantity": new_available,
                "reservedQuantity": new_reserved,
                "listingStatus": new_status,
                "cropStatusKey": f"{current['cropId']}#{new_status}",
                "districtStatusKey": f"{current['stateCode']}_{current['districtSlug']}#{new_status}",
                "updatedAt": now,
            }
        )
        listing_tx_state["updated_listing"] = updated
        return updated

    run_transaction(f"/listings/{listing_id}", _restore_listing)

    event_id = generate_id("oev")
    event_doc = {
        "schemaVersion": 1,
        "eventId": event_id,
        "orderId": order_id,
        "eventType": "cancelled",
        "previousStatus": tx_state["prev_status"],
        "newStatus": "cancelled",
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role,
        "summary": reason or f"Order cancelled; {qty_to_restore} {updated_order['unitCode']} restored to listing.",
        "createdAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="order.cancelled",
        target_entity="order",
        target_id=order_id,
        summary=event_doc["summary"],
        now_iso=now,
    )

    updates = _order_index_updates(updated_order)
    updates[f"orderEvents/{order_id}/{event_id}"] = event_doc
    updates[audit_path] = audit_doc

    restored = listing_tx_state.get("updated_listing")
    if isinstance(restored, dict):
        d_key = f"{restored['stateCode']}_{restored['districtSlug']}"
        updates[f"indexes/listingsByFarmer/{restored['farmerUid']}/{listing_id}/listingStatus"] = restored["listingStatus"]
        updates[f"indexes/listingsByFarmer/{restored['farmerUid']}/{listing_id}/availableQuantity"] = restored["availableQuantity"]
        updates[f"indexes/listingsByCrop/{restored['cropId']}/{listing_id}/listingStatus"] = restored["listingStatus"]
        updates[f"indexes/listingsByCrop/{restored['cropId']}/{listing_id}/availableQuantity"] = restored["availableQuantity"]
        updates[f"indexes/listingsByDistrict/{d_key}/{listing_id}/listingStatus"] = restored["listingStatus"]
        updates[f"indexes/listingsByDistrict/{d_key}/{listing_id}/availableQuantity"] = restored["availableQuantity"]
        if restored.get("orgId"):
            updates[f"indexes/listingsByOrg/{restored['orgId']}/{listing_id}/listingStatus"] = restored["listingStatus"]
            updates[f"indexes/listingsByOrg/{restored['orgId']}/{listing_id}/availableQuantity"] = restored["availableQuantity"]

    update_paths(updates)
    return decorate_order(updated_order)


def complete_order(actor_user, order_id: str, reason: str = "") -> dict[str, Any]:
    """Allow seller farmer, authorised FPO operator, or admin to mark an order completed."""
    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        raise FirebaseValidationError("Order not found.")
    if actor_user.role not in ("farmer", "fpo_operator", "admin"):
        raise PermissionDenied("Only the seller farmer, authorised FPO operator, or admin can complete an order.")
    assert_can_view_order(actor_user, order_doc)

    now = utc_now_iso()
    tx_state: dict[str, Any] = {"prev_status": None, "updated_order": None}

    def _complete_tx(current):
        if not isinstance(current, dict):
            raise FirebaseValidationError("Order not found.")
        prev = current.get("orderStatus", "")
        ensure_order_completable(prev)
        tx_state["prev_status"] = prev
        updated = dict(current)
        updated["orderStatus"] = "completed"
        updated["updatedAt"] = now
        tx_state["updated_order"] = updated
        return updated

    run_transaction(f"/orders/{order_id}", _complete_tx)
    updated_order = tx_state["updated_order"]

    event_id = generate_id("oev")
    event_doc = {
        "schemaVersion": 1,
        "eventId": event_id,
        "orderId": order_id,
        "eventType": "completed",
        "previousStatus": tx_state["prev_status"],
        "newStatus": "completed",
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role,
        "summary": reason or "Order marked as completed.",
        "createdAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="order.completed",
        target_entity="order",
        target_id=order_id,
        summary=f"Order {order_id} completed.",
        now_iso=now,
    )

    updates = _order_index_updates(updated_order)
    updates[f"orderEvents/{order_id}/{event_id}"] = event_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_order(updated_order)


def declare_off_platform_payment(
    buyer_user,
    order_id: str,
    validated_data: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """Record an off-platform payment declaration by the order's buyer (no payment gateway)."""
    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        raise FirebaseValidationError("Order not found.")
    if buyer_user.role != "buyer" or order_doc.get("buyerUid") != buyer_user.uid:
        raise PermissionDenied("Only the buyer on this order can declare a payment.")
    if order_doc.get("orderStatus") == "cancelled":
        raise FirebaseValidationError("Cannot record payment for a cancelled order.")

    now = utc_now_iso()
    idem_key = validated_data["idempotencyKey"]
    claim = _claim_idempotency("payment_create", idem_key, buyer_user.uid, now)
    if claim["already_created_id"]:
        existing_pay = read_node(f"/paymentRecords/{claim['already_created_id']}")
        if isinstance(existing_pay, dict):
            return decorate_payment(existing_pay), False

    try:
        amount_paise = int(validated_data["amountPaise"])
        if amount_paise > int(order_doc["totalOrderAmountPaise"]):
            raise FirebaseValidationError("Declared payment amount cannot exceed total order value.")

        pay_id = generate_id("pay")
        pay_doc = {
            "schemaVersion": 1,
            "paymentId": pay_id,
            "orderId": order_id,
            "payerUid": buyer_user.uid,
            "payeeUid": order_doc["farmerUid"],
            "paymentMethod": validated_data["paymentMethod"],
            "paymentDirection": "buyer_to_farmer",
            "amountPaise": amount_paise,
            "currency": "INR",
            "transactionReference": validated_data["transactionReference"],
            "paymentStatus": "pending_verification",
            "paidAt": now,
            "verifiedByUid": None,
            "verifiedAt": None,
            "idempotencyKey": idem_key,
            "createdAt": now,
            "updatedAt": now,
        }

        updated_order = dict(order_doc)
        if order_doc.get("paymentStatus") == "unpaid":
            updated_order["paymentStatus"] = "pending"
        updated_order["updatedAt"] = now

        event_id = generate_id("oev")
        event_doc = {
            "schemaVersion": 1,
            "eventId": event_id,
            "orderId": order_id,
            "eventType": "payment_updated",
            "previousStatus": order_doc["orderStatus"],
            "newStatus": order_doc["orderStatus"],
            "actorUid": buyer_user.uid,
            "actorRole": "buyer",
            "summary": f"Buyer declared off-platform {pay_doc['paymentMethod'].upper()} payment of INR {paise_to_rupees_display(amount_paise)} (Ref: {pay_doc['transactionReference']}).",
            "createdAt": now,
        }
        ntf_path, ntf_doc = _notification_payload(
            recipient_uid=order_doc["farmerUid"],
            notification_type="payment_settled",
            title=f"Payment declared for Order {order_id}",
            body=event_doc["summary"],
            entity_type="order",
            entity_id=order_id,
            now_iso=now,
        )
        audit_path, audit_doc = _audit_payload(
            actor_uid=buyer_user.uid,
            actor_role=buyer_user.role,
            action="payment.declared",
            target_entity="paymentRecord",
            target_id=pay_id,
            summary=event_doc["summary"],
            now_iso=now,
        )

        updates = _order_index_updates(updated_order)
        updates[f"paymentRecords/{pay_id}"] = pay_doc
        updates[f"indexes/paymentsByOrder/{order_id}/{pay_id}"] = {
            "paymentStatus": "pending_verification",
            "amountPaise": amount_paise,
            "updatedAt": now,
        }
        updates[f"orderEvents/{order_id}/{event_id}"] = event_doc
        updates[ntf_path] = ntf_doc
        updates[audit_path] = audit_doc
        updates[f"idempotencyKeys/payment_create/{idem_key}"] = {
            "status": "completed",
            "resourceType": "payment",
            "resourceId": pay_id,
            "actorUid": buyer_user.uid,
            "createdAt": now,
            "expiresAt": _idempotency_expires_at(now),
        }
        update_paths(updates)
        return decorate_payment(pay_doc), True
    except Exception:
        delete_node(f"/idempotencyKeys/payment_create/{idem_key}")
        raise


def settle_payment_record(actor_user, order_id: str, payment_id: str) -> dict[str, Any]:
    """Allow seller farmer, authorised FPO operator, or admin to mark a declared payment as settled."""
    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        raise FirebaseValidationError("Order not found.")
    if actor_user.role not in ("farmer", "fpo_operator", "admin"):
        raise PermissionDenied("Only the payee farmer, authorised FPO operator, or admin can verify payment settlement.")
    assert_can_view_order(actor_user, order_doc)

    pay_doc = read_node(f"/paymentRecords/{payment_id}")
    if not isinstance(pay_doc, dict) or pay_doc.get("orderId") != order_id:
        raise FirebaseValidationError("Payment record not found for this order.")
    if pay_doc.get("paymentStatus") == "settled":
        return decorate_payment(pay_doc)

    now = utc_now_iso()
    updated_pay = dict(pay_doc)
    updated_pay.update(
        {
            "paymentStatus": "settled",
            "verifiedByUid": actor_user.uid,
            "verifiedAt": now,
            "updatedAt": now,
        }
    )

    # Compute aggregate settled amount across all payments on this order
    pay_idx = read_node(f"/indexes/paymentsByOrder/{order_id}") or {}
    settled_sum = int(updated_pay["amountPaise"])
    if isinstance(pay_idx, dict):
        for pid in pay_idx.keys():
            if pid == payment_id:
                continue
            other = read_node(f"/paymentRecords/{pid}")
            if isinstance(other, dict) and other.get("paymentStatus") == "settled":
                settled_sum += int(other.get("amountPaise", 0))

    new_order_payment_status = (
        "paid" if settled_sum >= int(order_doc["totalOrderAmountPaise"]) else "partially_paid"
    )
    updated_order = dict(order_doc)
    updated_order["paymentStatus"] = new_order_payment_status
    updated_order["updatedAt"] = now

    event_id = generate_id("oev")
    event_doc = {
        "schemaVersion": 1,
        "eventId": event_id,
        "orderId": order_id,
        "eventType": "payment_updated",
        "previousStatus": order_doc["orderStatus"],
        "newStatus": order_doc["orderStatus"],
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role,
        "summary": f"Payment {payment_id} verified as settled (Order payment status: {new_order_payment_status}).",
        "createdAt": now,
    }
    ntf_path, ntf_doc = _notification_payload(
        recipient_uid=order_doc["buyerUid"],
        notification_type="payment_settled",
        title=f"Payment verified for Order {order_id}",
        body=f"Seller confirmed receipt of INR {paise_to_rupees_display(updated_pay['amountPaise'])}.",
        entity_type="order",
        entity_id=order_id,
        now_iso=now,
    )
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="payment.settled",
        target_entity="paymentRecord",
        target_id=payment_id,
        summary=event_doc["summary"],
        now_iso=now,
    )

    updates = _order_index_updates(updated_order)
    updates[f"paymentRecords/{payment_id}"] = updated_pay
    updates[f"indexes/paymentsByOrder/{order_id}/{payment_id}/paymentStatus"] = "settled"
    updates[f"indexes/paymentsByOrder/{order_id}/{payment_id}/updatedAt"] = now
    updates[f"orderEvents/{order_id}/{event_id}"] = event_doc
    updates[ntf_path] = ntf_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_payment(updated_pay)

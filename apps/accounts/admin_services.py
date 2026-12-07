"""Admin management services: statistics, user status, verifications, listing moderation, and disputes."""

from __future__ import annotations

from typing import Any

from apps.listings.services import _listing_index_updates, paise_to_rupees_display
from apps.listings.state_machine import STATUS_BADGE_META
from apps.offers.services import _notification_payload
from apps.orders.services import _order_index_updates, cancel_order, decorate_order
from services.firebase.auth_client import revoke_user_tokens
from services.firebase.exceptions import FirebaseServiceError, FirebaseValidationError
from services.firebase.rtdb import generate_id, read_node, update_paths, utc_now_iso

from .services import _audit_payload


def get_admin_overview_stats() -> dict[str, int]:
    """Compute platform overview counts cleanly from RTDB nodes."""
    users = read_node("/users") or {}
    verifications = read_node("/verificationRecords") or {}
    listings = read_node("/listings") or {}
    orders = read_node("/orders") or {}
    pb_prices = read_node("/marketPrices/PB") or {}
    hr_prices = read_node("/marketPrices/HR") or {}

    price_count = 0
    for tree in (pb_prices, hr_prices):
        if isinstance(tree, dict):
            for month_map in tree.values():
                if isinstance(month_map, dict):
                    price_count += len(month_map)

    pending_verifications = sum(
        1
        for v in (verifications.values() if isinstance(verifications, dict) else [])
        if isinstance(v, dict) and v.get("verificationStatus") in ("pending", "under_review")
    )
    active_listings = sum(
        1
        for l in (listings.values() if isinstance(listings, dict) else [])
        if isinstance(l, dict) and l.get("listingStatus") in ("active", "partially_sold")
    )
    disputed_orders = sum(
        1
        for o in (orders.values() if isinstance(orders, dict) else [])
        if isinstance(o, dict) and o.get("orderStatus") == "disputed"
    )

    return {
        "usersCount": len(users) if isinstance(users, dict) else 0,
        "pendingVerifications": pending_verifications,
        "activeListings": active_listings,
        "ordersCount": len(orders) if isinstance(orders, dict) else 0,
        "disputedOrders": disputed_orders,
        "marketPricesCount": price_count,
    }


def list_all_users(role_filter: str = "", status_filter: str = "") -> list[dict[str, Any]]:
    raw = read_node("/users") or {}
    if not isinstance(raw, dict):
        return []
    users = [u for u in raw.values() if isinstance(u, dict)]
    if role_filter:
        users = [u for u in users if u.get("role") == role_filter]
    if status_filter:
        users = [u for u in users if u.get("accountStatus") == status_filter]
    users.sort(key=lambda u: u.get("createdAt", ""), reverse=True)
    return users


def update_user_account_status(admin_user, target_uid: str, new_status: str) -> dict[str, Any]:
    if new_status not in ("active", "suspended", "deactivated"):
        raise FirebaseValidationError("Invalid account status.")
    if target_uid == admin_user.uid and new_status != "active":
        raise FirebaseValidationError("Administrators cannot suspend or deactivate their own account.")

    user_doc = read_node(f"/users/{target_uid}")
    if not isinstance(user_doc, dict):
        raise FirebaseValidationError("User not found.")

    now = utc_now_iso()
    if new_status in ("suspended", "deactivated"):
        try:
            revoke_user_tokens(target_uid)
        except FirebaseServiceError:
            pass

    audit_path, audit_doc = _audit_payload(
        actor_uid=admin_user.uid,
        actor_role=admin_user.role,
        action="admin.user_status_updated",
        target_entity="user",
        target_id=target_uid,
        summary=f"Changed user {target_uid} accountStatus to '{new_status}'.",
        now_iso=now,
    )
    update_paths(
        {
            f"users/{target_uid}/accountStatus": new_status,
            f"users/{target_uid}/updatedAt": now,
            audit_path: audit_doc,
        }
    )
    user_doc["accountStatus"] = new_status
    user_doc["updatedAt"] = now
    return user_doc


def list_verification_records(status_filter: str = "") -> list[dict[str, Any]]:
    raw = read_node("/verificationRecords") or {}
    if not isinstance(raw, dict):
        return []
    items = [v for v in raw.values() if isinstance(v, dict)]
    if status_filter:
        items = [v for v in items if v.get("verificationStatus") == status_filter]
    items.sort(key=lambda v: v.get("submittedAt", ""), reverse=True)
    return items


def review_verification_record(
    admin_user,
    verification_id: str,
    decision: str,
    rejection_reason: str = "",
) -> dict[str, Any]:
    if decision not in ("approved", "rejected"):
        raise FirebaseValidationError("Decision must be 'approved' or 'rejected'.")
    if decision == "rejected" and not rejection_reason.strip():
        raise FirebaseValidationError("A rejection reason is required when rejecting verification.")

    ver_doc = read_node(f"/verificationRecords/{verification_id}")
    if not isinstance(ver_doc, dict):
        raise FirebaseValidationError("Verification record not found.")

    now = utc_now_iso()
    owner_uid = ver_doc["ownerUid"]
    subject_type = ver_doc["subjectType"]
    subject_id = ver_doc["subjectId"]
    user_ver_status = "verified" if decision == "approved" else "rejected"
    public_badge = "verified" if decision == "approved" else "unverified"

    updated_ver = dict(ver_doc)
    updated_ver.update(
        {
            "verificationStatus": decision,
            "reviewedByUid": admin_user.uid,
            "reviewedAt": now,
            "rejectionReason": rejection_reason.strip() if decision == "rejected" else None,
            "updatedAt": now,
        }
    )

    updates: dict[str, Any] = {
        f"verificationRecords/{verification_id}": updated_ver,
        f"users/{owner_uid}/verificationStatus": user_ver_status,
        f"users/{owner_uid}/updatedAt": now,
        f"publicProfiles/{owner_uid}/verificationBadge": public_badge,
        f"publicProfiles/{owner_uid}/updatedAt": now,
    }

    if subject_type == "farmer" and read_node(f"/farmerProfiles/{subject_id}"):
        updates[f"farmerProfiles/{subject_id}/verificationStatus"] = user_ver_status
        updates[f"farmerProfiles/{subject_id}/kycVerificationId"] = verification_id
        updates[f"farmerProfiles/{subject_id}/updatedAt"] = now
    elif subject_type == "buyer" and read_node(f"/buyerProfiles/{subject_id}"):
        updates[f"buyerProfiles/{subject_id}/verificationStatus"] = user_ver_status
        updates[f"buyerProfiles/{subject_id}/kycVerificationId"] = verification_id
        updates[f"buyerProfiles/{subject_id}/updatedAt"] = now
    elif subject_type == "fpo" and read_node(f"/organisations/{subject_id}"):
        updates[f"organisations/{subject_id}/verificationStatus"] = user_ver_status
        updates[f"organisations/{subject_id}/verificationId"] = verification_id
        updates[f"organisations/{subject_id}/updatedAt"] = now
    elif subject_type == "farm" and read_node(f"/farms/{subject_id}"):
        updates[f"farms/{subject_id}/verificationStatus"] = user_ver_status
        updates[f"farms/{subject_id}/verificationId"] = verification_id
        updates[f"farms/{subject_id}/updatedAt"] = now

    ntf_path, ntf_doc = _notification_payload(
        recipient_uid=owner_uid,
        notification_type="verification_updated",
        title=f"Verification {decision}",
        body=(
            "Your verification request has been approved."
            if decision == "approved"
            else f"Your verification request was rejected: {rejection_reason.strip()}"
        ),
        entity_type="verification",
        entity_id=verification_id,
        now_iso=now,
    )
    audit_path, audit_doc = _audit_payload(
        actor_uid=admin_user.uid,
        actor_role=admin_user.role,
        action="verification.reviewed",
        target_entity="verificationRecord",
        target_id=verification_id,
        summary=f"Admin {decision} verification {verification_id} ({subject_type}/{subject_id}).",
        now_iso=now,
    )
    updates[ntf_path] = ntf_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return updated_ver


def list_all_listings_for_moderation(status_filter: str = "") -> list[dict[str, Any]]:
    raw = read_node("/listings") or {}
    if not isinstance(raw, dict):
        return []
    items = []
    for doc in raw.values():
        if not isinstance(doc, dict):
            continue
        if status_filter and doc.get("listingStatus") != status_filter:
            continue
        decorated = dict(doc)
        label, color = STATUS_BADGE_META.get(doc.get("listingStatus", ""), ("Unknown", "secondary"))
        decorated["statusLabel"] = label
        decorated["statusColor"] = color
        decorated["askingPriceInr"] = paise_to_rupees_display(doc.get("askingPricePerUnitPaise"))
        items.append(decorated)
    items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return items


def moderate_listing(admin_user, listing_id: str, new_status: str, reason: str = "") -> dict[str, Any]:
    if new_status not in ("active", "paused", "rejected", "closed"):
        raise FirebaseValidationError("Moderation target status must be active, paused, rejected, or closed.")
    old_doc = read_node(f"/listings/{listing_id}")
    if not isinstance(old_doc, dict):
        raise FirebaseValidationError("Listing not found.")

    now = utc_now_iso()
    updated_doc = dict(old_doc)
    updated_doc.update(
        {
            "listingStatus": new_status,
            "cropStatusKey": f"{old_doc['cropId']}#{new_status}",
            "districtStatusKey": f"{old_doc['stateCode']}_{old_doc['districtSlug']}#{new_status}",
            "updatedAt": now,
        }
    )

    audit_path, audit_doc = _audit_payload(
        actor_uid=admin_user.uid,
        actor_role=admin_user.role,
        action="admin.listing_moderated",
        target_entity="listing",
        target_id=listing_id,
        summary=f"Moderated listing {listing_id} to '{new_status}'. {reason}".strip(),
        now_iso=now,
    )
    updates = _listing_index_updates(updated_doc, old_listing=old_doc)
    updates[audit_path] = audit_doc
    update_paths(updates)
    return updated_doc


def list_all_orders_for_admin(status_filter: str = "") -> list[dict[str, Any]]:
    raw = read_node("/orders") or {}
    if not isinstance(raw, dict):
        return []
    items = []
    for doc in raw.values():
        if not isinstance(doc, dict):
            continue
        if status_filter and doc.get("orderStatus") != status_filter:
            continue
        items.append(decorate_order(doc))
    items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return items


def update_order_dispute_status(
    admin_user,
    order_id: str,
    target_status: str,
    reason: str = "",
) -> dict[str, Any]:
    if target_status not in ("disputed", "confirmed", "completed", "cancelled"):
        raise FirebaseValidationError("Invalid dispute resolution status.")
    if target_status == "cancelled":
        return cancel_order(admin_user, order_id, reason=reason or "Cancelled by admin dispute resolution.")

    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        raise FirebaseValidationError("Order not found.")

    now = utc_now_iso()
    prev = order_doc.get("orderStatus")
    updated_order = dict(order_doc)
    updated_order["orderStatus"] = target_status
    updated_order["updatedAt"] = now

    event_id = generate_id("oev")
    event_doc = {
        "schemaVersion": 1,
        "eventId": event_id,
        "orderId": order_id,
        "eventType": "disputed" if target_status == "disputed" else "completed",
        "previousStatus": prev,
        "newStatus": target_status,
        "actorUid": admin_user.uid,
        "actorRole": "admin",
        "summary": reason or f"Admin updated order status from '{prev}' to '{target_status}'.",
        "createdAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=admin_user.uid,
        actor_role=admin_user.role,
        action="admin.order_dispute_updated",
        target_entity="order",
        target_id=order_id,
        summary=event_doc["summary"],
        now_iso=now,
    )

    updates = _order_index_updates(updated_order)
    updates[f"orderEvents/{order_id}/{event_id}"] = event_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_order(updated_order)

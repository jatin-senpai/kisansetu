"""RTDB services for user-scoped in-app notifications (/notifications/{recipientUid})."""

from __future__ import annotations

from typing import Any

from services.firebase.exceptions import FirebaseValidationError
from services.firebase.rtdb import read_node, update_paths, utc_now_iso

NOTIFICATION_TYPE_META: dict[str, tuple[str, str]] = {
    "offer_received": ("Offer Received", "bi-chat-left-text text-ks-green"),
    "offer_countered": ("Counter Offer", "bi-arrow-left-right text-warning"),
    "offer_accepted": ("Offer Accepted", "bi-check-circle text-success"),
    "offer_rejected": ("Offer Declined", "bi-x-circle text-danger"),
    "order_created": ("Order Created", "bi-bag-check text-ks-green"),
    "order_cancelled": ("Order Cancelled", "bi-bag-x text-danger"),
    "order_completed": ("Order Completed", "bi-patch-check text-success"),
    "payment_declared": ("Payment Declared", "bi-cash-coin text-warning"),
    "payment_settled": ("Payment Settled", "bi-check2-all text-success"),
    "transport_assigned": ("Transport Assigned", "bi-truck text-primary"),
    "transport_updated": ("Delivery Update", "bi-geo-alt text-info"),
    "delivery_completed": ("Delivery Completed", "bi-truck text-success"),
}


def _resolve_target_url(user_role: str, entity_type: str | None, entity_id: str | None) -> str | None:
    if not entity_type or not entity_id:
        return None
    if entity_type == "transport_job":
        if user_role in ("transporter", "admin"):
            return f"/transporter/jobs/{entity_id}/"
        return None
    if entity_type == "order":
        if user_role == "farmer":
            return f"/farmer/orders/{entity_id}/"
        if user_role == "buyer":
            return f"/buyer/orders/{entity_id}/"
        if user_role == "fpo_operator":
            return f"/fpo/orders/{entity_id}/"
        if user_role == "admin":
            return "/admin-panel/orders/"
    if entity_type == "offer":
        if user_role == "farmer":
            return f"/farmer/offers/{entity_id}/"
        if user_role == "buyer":
            return f"/buyer/offers/{entity_id}/"
        if user_role == "fpo_operator":
            return f"/fpo/offers/{entity_id}/"
    if entity_type == "listing":
        return f"/marketplace/listings/{entity_id}/"
    return None


def decorate_notification(doc: dict[str, Any], user_role: str = "") -> dict[str, Any]:
    item = dict(doc)
    ntype = doc.get("notificationType", "")
    label, icon_class = NOTIFICATION_TYPE_META.get(ntype, ("Update", "bi-bell text-ks-green"))
    item["typeLabel"] = label
    item["iconClass"] = icon_class
    item["targetUrl"] = _resolve_target_url(user_role, doc.get("entityType"), doc.get("entityId"))
    return item


def list_notifications_for_user(user, unread_only: bool = False) -> dict[str, Any]:
    """Read /notifications/{user.uid} only — strict owner isolation."""
    raw = read_node(f"/notifications/{user.uid}") or {}
    all_items: list[dict[str, Any]] = []
    if isinstance(raw, dict):
        for nid, doc in raw.items():
            if isinstance(doc, dict) and doc.get("recipientUid", user.uid) == user.uid:
                merged = dict(doc)
                merged.setdefault("notificationId", nid)
                all_items.append(decorate_notification(merged, user.role))

    all_items.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    unread_count = sum(1 for item in all_items if not item.get("isRead"))
    filtered = [item for item in all_items if not item.get("isRead")] if unread_only else all_items
    return {
        "notifications": filtered,
        "unreadCount": unread_count,
        "totalCount": len(all_items),
    }


def mark_notification_read(user, notification_id: str) -> dict[str, Any]:
    """Mark a single notification belonging to user.uid as read."""
    path = f"notifications/{user.uid}/{notification_id}"
    doc = read_node(f"/{path}")
    if not isinstance(doc, dict) or doc.get("recipientUid", user.uid) != user.uid:
        raise FirebaseValidationError("Notification not found.")

    if doc.get("isRead"):
        return decorate_notification(doc, user.role)

    now = utc_now_iso()
    updated = dict(doc)
    updated["isRead"] = True
    updated["readAt"] = now
    update_paths({path: updated})
    return decorate_notification(updated, user.role)


def mark_all_notifications_read(user) -> int:
    """Mark every unread notification under /notifications/{user.uid} as read atomically."""
    raw = read_node(f"/notifications/{user.uid}") or {}
    if not isinstance(raw, dict):
        return 0

    now = utc_now_iso()
    updates: dict[str, Any] = {}
    for nid, doc in raw.items():
        if isinstance(doc, dict) and doc.get("recipientUid", user.uid) == user.uid and not doc.get("isRead"):
            updates[f"notifications/{user.uid}/{nid}/isRead"] = True
            updates[f"notifications/{user.uid}/{nid}/readAt"] = now

    if updates:
        update_paths(updates)
    return len(updates) // 2

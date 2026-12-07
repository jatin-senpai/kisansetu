"""Explicit state-machine rules for Offers and Counteroffers."""

from __future__ import annotations

from services.firebase.exceptions import FirebaseValidationError

OFFER_STATUSES = ("pending", "countered", "accepted", "rejected", "withdrawn", "expired")
OPEN_OFFER_STATUSES = ("pending", "countered")
DELIVERY_PREFERENCES = ("farm_pickup", "mandi_dropoff", "buyer_transport")

DELIVERY_PREFERENCE_LABELS = {
    "farm_pickup": "Farm Pickup (Buyer arranges transport)",
    "mandi_dropoff": "Mandi Drop-off (Farmer delivers to mandi)",
    "buyer_transport": "Buyer Transport / Mill Fleet",
}

OFFER_BADGE_META = {
    "pending": ("Pending", "warning"),
    "countered": ("Countered", "info"),
    "accepted": ("Accepted", "success"),
    "rejected": ("Rejected", "danger"),
    "withdrawn": ("Withdrawn", "secondary"),
    "expired": ("Expired", "secondary"),
}


def ensure_offer_is_open(offer_doc: dict, now_iso: str) -> None:
    status_val = offer_doc.get("offerStatus")
    if status_val not in OPEN_OFFER_STATUSES:
        raise FirebaseValidationError(
            f"Offer cannot be modified while its status is '{status_val}'."
        )
    expires_at = offer_doc.get("expiresAt")
    if expires_at and str(expires_at) <= now_iso:
        raise FirebaseValidationError("This offer has already expired.")

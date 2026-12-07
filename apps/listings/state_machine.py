"""Explicit state-machine validation for Produce Listing status transitions."""

from __future__ import annotations

from services.firebase.exceptions import FirebaseValidationError

LISTING_STATUSES = (
    "draft",
    "pending_review",
    "active",
    "paused",
    "reserved",
    "partially_sold",
    "sold",
    "closed",
    "expired",
    "rejected",
)

INITIAL_CREATE_STATUSES = ("draft", "active")

STATUS_BADGE_META = {
    "draft": ("Draft", "secondary"),
    "pending_review": ("Pending Review", "warning"),
    "active": ("Active", "success"),
    "paused": ("Paused", "warning"),
    "reserved": ("Reserved", "info"),
    "partially_sold": ("Partially Sold", "primary"),
    "sold": ("Sold", "dark"),
    "closed": ("Closed", "secondary"),
    "expired": ("Expired", "secondary"),
    "rejected": ("Rejected", "danger"),
}

PAUSE_ALLOWED_FROM = ("active", "partially_sold")
ACTIVATE_ALLOWED_FROM = ("draft", "paused")
CLOSE_ALLOWED_FROM = ("draft", "pending_review", "active", "paused", "partially_sold", "reserved")
EDIT_ALLOWED_FROM = ("draft", "pending_review", "active", "paused", "partially_sold")


def resolve_pause_status(current_status: str) -> str:
    if current_status not in PAUSE_ALLOWED_FROM:
        raise FirebaseValidationError(
            f"Cannot pause a listing while its status is '{current_status}'."
        )
    return "paused"


def resolve_activate_status(current_status: str, available_qty: int, reserved_qty: int) -> str:
    if current_status not in ACTIVATE_ALLOWED_FROM:
        raise FirebaseValidationError(
            f"Cannot activate a listing while its status is '{current_status}'."
        )
    if available_qty <= 0:
        raise FirebaseValidationError("Cannot activate a listing with zero available quantity.")
    return "partially_sold" if reserved_qty > 0 else "active"


def resolve_close_status(current_status: str) -> str:
    if current_status not in CLOSE_ALLOWED_FROM:
        raise FirebaseValidationError(
            f"Cannot close a listing while its status is '{current_status}'."
        )
    return "closed"

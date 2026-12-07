"""Explicit state machines for Orders and Payment Records."""

from __future__ import annotations

from services.firebase.exceptions import FirebaseValidationError

ORDER_STATUSES = (
    "confirmed",
    "transport_assigned",
    "in_transit",
    "delivered",
    "completed",
    "cancelled",
    "disputed",
)

PAYMENT_STATUSES = ("unpaid", "pending", "partially_paid", "paid", "failed", "refunded")
PAYMENT_METHODS = ("upi", "neft", "rtgs", "imps", "mandi_settlement", "cash_verified")
PAYMENT_DIRECTIONS = ("buyer_to_escrow", "buyer_to_farmer", "platform_to_farmer", "refund")

ORDER_BADGE_META = {
    "confirmed": ("Confirmed", "primary"),
    "transport_assigned": ("Transport Scheduled", "info"),
    "in_transit": ("In Transit", "warning"),
    "delivered": ("Delivered", "success"),
    "completed": ("Completed", "dark"),
    "cancelled": ("Cancelled", "secondary"),
    "disputed": ("Disputed", "danger"),
}

PAYMENT_BADGE_META = {
    "unpaid": ("Unpaid", "secondary"),
    "pending": ("Pending Verification", "warning"),
    "partially_paid": ("Partially Paid", "info"),
    "paid": ("Paid / Settled", "success"),
    "failed": ("Failed", "danger"),
    "refunded": ("Refunded", "secondary"),
    "pending_verification": ("Pending Verification", "warning"),
    "settled": ("Settled", "success"),
}

CANCELLABLE_ORDER_STATUSES = ("confirmed", "transport_assigned")
COMPLETABLE_ORDER_STATUSES = ("confirmed", "transport_assigned", "in_transit", "delivered")


def ensure_order_cancellable(current_status: str) -> None:
    if current_status not in CANCELLABLE_ORDER_STATUSES:
        raise FirebaseValidationError(
            f"Order cannot be cancelled while its status is '{current_status}'."
        )


def ensure_order_completable(current_status: str) -> None:
    if current_status not in COMPLETABLE_ORDER_STATUSES:
        raise FirebaseValidationError(
            f"Order cannot be completed while its status is '{current_status}'."
        )

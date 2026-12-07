"""Explicit state machine for Transport Jobs and Order status synchronization."""

from __future__ import annotations

from services.firebase.exceptions import FirebaseValidationError

VEHICLE_TYPES = (
    "tractor_trolley",
    "pickup_3t",
    "mini_truck_10t",
    "truck_16t",
    "container_25t",
)

TRANSPORT_STATUSES = (
    "unassigned",
    "assigned",
    "en_route_pickup",
    "picked_up",
    "in_transit",
    "delivered",
    "cancelled",
)

TRANSPORT_BADGE_META = {
    "unassigned": ("Unassigned", "secondary"),
    "assigned": ("Scheduled", "primary"),
    "en_route_pickup": ("En Route to Pickup", "info"),
    "picked_up": ("Picked Up", "warning"),
    "in_transit": ("In Transit", "warning"),
    "delivered": ("Delivered", "success"),
    "cancelled": ("Cancelled", "secondary"),
}

ALLOWED_TRANSPORT_TRANSITIONS = {
    "assigned": ("en_route_pickup", "picked_up", "cancelled"),
    "en_route_pickup": ("picked_up", "cancelled"),
    "picked_up": ("in_transit", "delivered"),
    "in_transit": ("delivered",),
    "delivered": (),
    "cancelled": (),
}


def validate_transport_transition(current_status: str, target_status: str) -> str:
    allowed = ALLOWED_TRANSPORT_TRANSITIONS.get(current_status, ())
    if target_status not in allowed:
        raise FirebaseValidationError(
            f"Cannot transition transport job from '{current_status}' to '{target_status}'."
        )
    return target_status

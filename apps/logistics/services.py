"""
RTDB services for Transport Jobs, Transporter assignment, and Delivery tracking.

Follows docs/database/rtdb-schema.md & security-rules.md:
- Transporters access ONLY jobs assigned to their `transporterUid` via
  `/indexes/transportJobsByTransporter/{transporterUid}/{jobId}`.
- Order status (`transport_assigned` -> `in_transit` -> `delivered`) and
  append-only `orderEvents` stay synchronized atomically.
"""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied

from apps.accounts.services import _audit_payload
from apps.listings.services import paise_to_rupees_display
from apps.offers.services import _notification_payload
from apps.orders.services import _order_index_updates, assert_can_view_order
from services.firebase.exceptions import FirebaseValidationError
from services.firebase.rtdb import generate_id, read_node, update_paths, utc_now_iso

from .state_machine import TRANSPORT_BADGE_META, validate_transport_transition


def decorate_transport_job(doc: dict[str, Any]) -> dict[str, Any]:
    item = dict(doc)
    label, color = TRANSPORT_BADGE_META.get(doc.get("transportStatus", ""), ("Unknown", "secondary"))
    item["statusLabel"] = label
    item["statusColor"] = color
    item["freightFeeInr"] = paise_to_rupees_display(doc.get("freightFeePaise"))
    return item


def list_active_transporters() -> list[dict[str, Any]]:
    """Return active transporter accounts for assignment dropdowns."""
    users = read_node("/users") or {}
    if not isinstance(users, dict):
        return []
    transporters = [
        {
            "uid": uid,
            "fullName": u.get("fullName", ""),
            "districtName": u.get("districtName", ""),
            "stateCode": u.get("stateCode", ""),
        }
        for uid, u in users.items()
        if isinstance(u, dict) and u.get("role") == "transporter" and u.get("accountStatus") == "active"
    ]
    transporters.sort(key=lambda t: t["fullName"].lower())
    return transporters


def assert_can_access_transport_job(user, job_doc: dict[str, Any]) -> None:
    if user.role == "admin":
        return
    if user.role == "transporter":
        if job_doc.get("transporterUid") != user.uid:
            raise PermissionDenied("You do not have permission to view another transporter's job.")
        return
    if user.role == "farmer" and job_doc.get("farmerUid") == user.uid:
        return
    if user.role == "buyer" and job_doc.get("buyerUid") == user.uid:
        return
    if user.role == "fpo_operator":
        order_doc = read_node(f"/orders/{job_doc['orderId']}") or {}
        if order_doc:
            assert_can_view_order(user, order_doc)
            return
    raise PermissionDenied("You do not have permission to access this transport job.")


def list_transport_jobs_for_user(user) -> list[dict[str, Any]]:
    if user.role == "transporter":
        idx = read_node(f"/indexes/transportJobsByTransporter/{user.uid}") or {}
        job_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "admin":
        raw = read_node("/transportJobs") or {}
        items = [decorate_transport_job(v) for v in raw.values() if isinstance(v, dict)] if isinstance(raw, dict) else []
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items
    else:
        raise PermissionDenied("Use order details to inspect transport jobs for your trades.")

    jobs = []
    for jid in job_ids:
        doc = read_node(f"/transportJobs/{jid}")
        if isinstance(doc, dict) and doc.get("transporterUid") == user.uid:
            jobs.append(decorate_transport_job(doc))
    jobs.sort(key=lambda x: x.get("scheduledPickupAt", ""), reverse=True)
    return jobs


def get_transport_jobs_for_order(order_id: str) -> list[dict[str, Any]]:
    idx = read_node(f"/indexes/transportJobsByOrder/{order_id}") or {}
    if not isinstance(idx, dict):
        return []
    jobs = []
    for jid in idx.keys():
        doc = read_node(f"/transportJobs/{jid}")
        if isinstance(doc, dict):
            jobs.append(decorate_transport_job(doc))
    return jobs


def get_transport_job_detail(user, job_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/transportJobs/{job_id}")
    if not isinstance(doc, dict):
        return None
    assert_can_access_transport_job(user, doc)
    order_doc = read_node(f"/orders/{doc['orderId']}") or {}
    farmer_pub = read_node(f"/publicProfiles/{doc['farmerUid']}") or {}
    buyer_pub = read_node(f"/publicProfiles/{doc['buyerUid']}") or {}
    return {
        "job": decorate_transport_job(doc),
        "order": order_doc,
        "farmerPublicProfile": farmer_pub,
        "buyerPublicProfile": buyer_pub,
    }


def assign_transport_job(
    actor_user,
    order_id: str,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    """Assign an active transporter to a confirmed order and update indexes atomically."""
    order_doc = read_node(f"/orders/{order_id}")
    if not isinstance(order_doc, dict):
        raise FirebaseValidationError("Order not found.")
    assert_can_view_order(actor_user, order_doc)

    if order_doc.get("orderStatus") not in ("confirmed", "transport_assigned"):
        raise FirebaseValidationError(
            f"Cannot assign transport while order status is '{order_doc.get('orderStatus')}'."
        )

    transporter_uid = validated_data["transporterUid"]
    transporter_user = read_node(f"/users/{transporter_uid}")
    if (
        not isinstance(transporter_user, dict)
        or transporter_user.get("role") != "transporter"
        or transporter_user.get("accountStatus") != "active"
    ):
        raise FirebaseValidationError("Selected transporter account is invalid or inactive.")

    listing_doc = read_node(f"/listings/{order_doc['listingId']}") or {}
    buyer_profile = read_node(f"/buyerProfiles/{order_doc['buyerUid']}") or {}
    buyer_user = read_node(f"/users/{order_doc['buyerUid']}") or {}

    pickup_state = listing_doc.get("stateCode") or "PB"
    pickup_district = listing_doc.get("districtName") or "Ludhiana"
    drop_state = buyer_profile.get("registeredStateCode") or buyer_user.get("stateCode") or "HR"
    drop_district = buyer_profile.get("registeredDistrictName") or buyer_user.get("districtName") or "Karnal"

    now = utc_now_iso()
    job_id = generate_id("trn")
    job_doc = {
        "schemaVersion": 1,
        "jobId": job_id,
        "orderId": order_id,
        "listingId": order_doc["listingId"],
        "farmerUid": order_doc["farmerUid"],
        "buyerUid": order_doc["buyerUid"],
        "transporterUid": transporter_uid,
        "vehicleNumber": validated_data["vehicleNumber"],
        "vehicleType": validated_data["vehicleType"],
        "pickupStateCode": pickup_state,
        "pickupDistrict": pickup_district,
        "dropStateCode": drop_state,
        "dropDistrict": drop_district,
        "scheduledPickupAt": validated_data["scheduledPickupAt"],
        "actualPickupAt": None,
        "actualDeliveryAt": None,
        "freightFeePaise": validated_data["freightFeePaise"],
        "currency": "INR",
        "transportStatus": "assigned",
        "proofOfDeliveryRef": None,
        "createdAt": now,
        "updatedAt": now,
    }

    updated_order = dict(order_doc)
    prev_status = order_doc["orderStatus"]
    updated_order["orderStatus"] = "transport_assigned"
    updated_order["updatedAt"] = now

    event_id = generate_id("oev")
    event_doc = {
        "schemaVersion": 1,
        "eventId": event_id,
        "orderId": order_id,
        "eventType": "transport_assigned",
        "previousStatus": prev_status,
        "newStatus": "transport_assigned",
        "actorUid": actor_user.uid,
        "actorRole": actor_user.role,
        "summary": f"Assigned transport job {job_id} (Vehicle {job_doc['vehicleNumber']}) to transporter {transporter_uid}.",
        "createdAt": now,
    }

    ntf_path, ntf_doc = _notification_payload(
        recipient_uid=transporter_uid,
        notification_type="transport_assigned",
        title=f"New pickup assigned: {pickup_district} -> {drop_district}",
        body=f"Order {order_id} scheduled for pickup at {job_doc['scheduledPickupAt']} ({job_doc['vehicleNumber']}).",
        entity_type="transport_job",
        entity_id=job_id,
        now_iso=now,
    )
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="transport.assigned",
        target_entity="transportJob",
        target_id=job_id,
        summary=event_doc["summary"],
        now_iso=now,
    )

    updates = _order_index_updates(updated_order)
    updates[f"transportJobs/{job_id}"] = job_doc
    updates[f"indexes/transportJobsByTransporter/{transporter_uid}/{job_id}"] = {
        "orderId": order_id,
        "transportStatus": "assigned",
        "pickupDistrict": pickup_district,
        "dropDistrict": drop_district,
        "scheduledPickupAt": job_doc["scheduledPickupAt"],
    }
    updates[f"indexes/transportJobsByOrder/{order_id}/{job_id}"] = True
    updates[f"orderEvents/{order_id}/{event_id}"] = event_doc
    updates[ntf_path] = ntf_doc
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_transport_job(job_doc)


def update_transport_job_status(
    actor_user,
    job_id: str,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    """Allow only the assigned transporter (or admin) to advance delivery milestones."""
    job_doc = read_node(f"/transportJobs/{job_id}")
    if not isinstance(job_doc, dict):
        raise FirebaseValidationError("Transport job not found.")

    if actor_user.role == "transporter":
        if job_doc.get("transporterUid") != actor_user.uid:
            raise PermissionDenied("You are not assigned to this transport job.")
    elif actor_user.role != "admin":
        raise PermissionDenied("Only the assigned transporter or an administrator can update transit status.")

    target_status = validate_transport_transition(
        job_doc.get("transportStatus", ""),
        validated_data["targetStatus"],
    )
    now = utc_now_iso()

    updated_job = dict(job_doc)
    updated_job["transportStatus"] = target_status
    updated_job["updatedAt"] = now
    if target_status == "picked_up" and not updated_job.get("actualPickupAt"):
        updated_job["actualPickupAt"] = now
    if target_status == "delivered":
        if not updated_job.get("actualPickupAt"):
            updated_job["actualPickupAt"] = now
        updated_job["actualDeliveryAt"] = now
        if validated_data.get("proofOfDeliveryRef"):
            updated_job["proofOfDeliveryRef"] = validated_data["proofOfDeliveryRef"]

    order_id = job_doc["orderId"]
    order_doc = read_node(f"/orders/{order_id}") or {}
    updates: dict[str, Any] = {
        f"transportJobs/{job_id}": updated_job,
        f"indexes/transportJobsByTransporter/{job_doc['transporterUid']}/{job_id}/transportStatus": target_status,
    }

    if isinstance(order_doc, dict) and order_doc:
        prev_order_status = order_doc.get("orderStatus", "transport_assigned")
        new_order_status = prev_order_status
        event_type = None
        if target_status in ("picked_up", "in_transit"):
            new_order_status = "in_transit"
            event_type = "dispatched"
        elif target_status == "delivered":
            new_order_status = "delivered"
            event_type = "delivered"

        if event_type:
            updated_order = dict(order_doc)
            updated_order["orderStatus"] = new_order_status
            updated_order["updatedAt"] = now
            updates.update(_order_index_updates(updated_order))
            ev_id = generate_id("oev")
            updates[f"orderEvents/{order_id}/{ev_id}"] = {
                "schemaVersion": 1,
                "eventId": ev_id,
                "orderId": order_id,
                "eventType": event_type,
                "previousStatus": prev_order_status,
                "newStatus": new_order_status,
                "actorUid": actor_user.uid,
                "actorRole": actor_user.role,
                "summary": validated_data.get("notes") or f"Transport job {job_id} updated to '{target_status}'.",
                "createdAt": now,
            }

        if target_status == "delivered":
            for recipient in (job_doc["farmerUid"], job_doc["buyerUid"]):
                n_path, n_doc = _notification_payload(
                    recipient_uid=recipient,
                    notification_type="delivery_completed",
                    title=f"Order {order_id} delivered",
                    body=f"Transporter {job_doc['vehicleNumber']} marked delivery complete.",
                    entity_type="order",
                    entity_id=order_id,
                    now_iso=now,
                )
                updates[n_path] = n_doc

    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="transport.status_updated",
        target_entity="transportJob",
        target_id=job_id,
        summary=f"Transport job {job_id} moved to '{target_status}'.",
        now_iso=now,
    )
    updates[audit_path] = audit_doc
    update_paths(updates)
    return decorate_transport_job(updated_job)

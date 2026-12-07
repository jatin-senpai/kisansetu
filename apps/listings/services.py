"""
Business logic and atomic RTDB index management for Produce Listings & FPO authorisation.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from django.core.exceptions import PermissionDenied

from apps.accounts.constants import STATE_NAMES
from apps.accounts.services import _audit_payload
from apps.crops.services import get_crop, get_quality_grade, get_unit, get_variety
from services.firebase.exceptions import FirebaseNotConfiguredError, FirebaseValidationError
from services.firebase.rtdb import generate_id, query_by_child, read_node, update_paths, utc_now_iso

from .state_machine import (
    EDIT_ALLOWED_FROM,
    resolve_activate_status,
    resolve_close_status,
    resolve_pause_status,
)


def make_district_slug(district_name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", district_name.strip().lower()).strip("_")


def paise_to_rupees_display(paise: int | None) -> str:
    if paise is None:
        return "0.00"
    rupees = paise // 100
    rem = paise % 100
    return f"{rupees:,}.{rem:02d}" if rem else f"{rupees:,}"


def _default_expires_at(now_iso: str) -> str:
    dt = datetime.strptime(now_iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (dt + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")


def list_farms_for_farmer(farmer_uid: str) -> list[dict[str, Any]]:
    """Read farmer's farms via `/indexes/farmsByFarmer/{farmerUid}`."""
    index = read_node(f"/indexes/farmsByFarmer/{farmer_uid}")
    if not isinstance(index, dict):
        return []
    farms = []
    for farm_id in index.keys():
        farm_doc = read_node(f"/farms/{farm_id}")
        if isinstance(farm_doc, dict) and farm_doc.get("farmerUid") == farmer_uid:
            farms.append(farm_doc)
    farms.sort(key=lambda item: item.get("createdAt", ""), reverse=True)
    return farms


def create_farm_for_farmer(actor_user, farmer_uid: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Create a `/farms/{farmId}` record owned by `farmer_uid` with atomic index update."""
    if actor_user.role == "farmer":
        if actor_user.uid != farmer_uid:
            raise PermissionDenied("Farmers can only register farms for their own account.")
        org_id = actor_user.org_id
    elif actor_user.role == "fpo_operator":
        org_id = verify_fpo_operator_for_farmer(actor_user, farmer_uid)
    elif actor_user.role == "admin":
        user_doc = read_node(f"/users/{farmer_uid}") or {}
        org_id = user_doc.get("orgId")
    else:
        raise PermissionDenied("Only farmers, authorised FPO operators, or admins can register farms.")

    now = utc_now_iso()
    farm_id = generate_id("frm")
    state_code = validated_data["stateCode"]
    farm_doc = {
        "schemaVersion": 1,
        "farmId": farm_id,
        "farmerUid": farmer_uid,
        "orgId": org_id,
        "farmName": validated_data["farmName"].strip(),
        "stateCode": state_code,
        "stateName": STATE_NAMES[state_code],
        "districtName": validated_data["districtName"],
        "tehsilOrBlock": validated_data["tehsilOrBlock"].strip(),
        "villageName": validated_data["villageName"].strip(),
        "areaInAcres": validated_data["areaInAcres"],
        "irrigationType": validated_data["irrigationType"],
        "soilType": validated_data["soilType"],
        "approxLatitude": None,
        "approxLongitude": None,
        "verificationId": None,
        "verificationStatus": "unverified",
        "isActive": True,
        "createdAt": now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action="farm.created",
        target_entity="farm",
        target_id=farm_id,
        summary=f"Registered farm '{farm_doc['farmName']}' for farmer {farmer_uid}.",
        now_iso=now,
    )
    update_paths(
        {
            f"farms/{farm_id}": farm_doc,
            f"indexes/farmsByFarmer/{farmer_uid}/{farm_id}": True,
            audit_path: audit_doc,
        }
    )
    return farm_doc


def verify_fpo_operator_for_farmer(operator_user, farmer_uid: str) -> str:
    """
    Strictly verify that an FPO operator is authorised to act for `farmer_uid`.

    Checks:
    1. Operator has an active FPO organisation (`org_id`).
    2. Operator is `leadAdminUid` or active manager (`president`/`secretary`/`aggregator`).
    3. Target `farmer_uid` exists as an active `farmer` AND has an active membership
       record in `/organisationMembers/{org_id}/{farmer_uid}`.
    """
    org_id = operator_user.org_id
    if not org_id:
        user_doc = read_node(f"/users/{operator_user.uid}") or {}
        org_id = user_doc.get("orgId")
    if not org_id:
        raise PermissionDenied("You must configure your FPO organisation before managing member listings.")

    org_doc = read_node(f"/organisations/{org_id}")
    if not isinstance(org_doc, dict) or org_doc.get("accountStatus") != "active":
        raise PermissionDenied("Your FPO organisation is inactive or missing.")

    is_lead = org_doc.get("leadAdminUid") == operator_user.uid
    if not is_lead:
        op_member = read_node(f"/organisationMembers/{org_id}/{operator_user.uid}")
        if (
            not isinstance(op_member, dict)
            or op_member.get("membershipStatus") != "active"
            or op_member.get("memberRole") not in ("president", "secretary", "aggregator")
        ):
            raise PermissionDenied("Your FPO membership does not allow managing farmer listings.")

    farmer_user = read_node(f"/users/{farmer_uid}")
    if (
        not isinstance(farmer_user, dict)
        or farmer_user.get("role") != "farmer"
        or farmer_user.get("accountStatus") != "active"
    ):
        raise PermissionDenied("Target farmer account is invalid or inactive.")

    member_doc = read_node(f"/organisationMembers/{org_id}/{farmer_uid}")
    if not isinstance(member_doc, dict) or member_doc.get("membershipStatus") != "active":
        raise PermissionDenied(
            "You are not authorised to manage listings for this farmer (not an active FPO member)."
        )
    return org_id


def list_authorised_fpo_farmers(operator_user) -> list[dict[str, Any]]:
    """Return active farmer members of the operator's FPO organisation."""
    org_id = operator_user.org_id
    if not org_id:
        user_doc = read_node(f"/users/{operator_user.uid}") or {}
        org_id = user_doc.get("orgId")
    if not org_id:
        return []

    members_map = read_node(f"/organisationMembers/{org_id}")
    if not isinstance(members_map, dict):
        return []

    members = []
    for member_uid, member_doc in members_map.items():
        if not isinstance(member_doc, dict) or member_doc.get("membershipStatus") != "active":
            continue
        user_doc = read_node(f"/users/{member_uid}")
        if isinstance(user_doc, dict) and user_doc.get("role") == "farmer" and user_doc.get("accountStatus") == "active":
            members.append(
                {
                    "uid": member_uid,
                    "fullName": user_doc.get("fullName", ""),
                    "username": user_doc.get("username", ""),
                    "districtName": user_doc.get("districtName", ""),
                    "stateCode": user_doc.get("stateCode", ""),
                    "memberRole": member_doc.get("memberRole", "member"),
                    "joinedAt": member_doc.get("joinedAt", ""),
                }
            )
    members.sort(key=lambda item: item["fullName"].lower())
    return members


def authorise_fpo_farmer_member(operator_user, identifier: str, member_role: str = "member") -> dict[str, Any]:
    """Authorise an existing active farmer account as a member of the operator's FPO."""
    org_id = operator_user.org_id
    if not org_id:
        user_doc = read_node(f"/users/{operator_user.uid}") or {}
        org_id = user_doc.get("orgId")
    if not org_id:
        raise PermissionDenied("Complete your FPO organisation profile before adding members.")

    org_doc = read_node(f"/organisations/{org_id}")
    if not isinstance(org_doc, dict) or org_doc.get("leadAdminUid") != operator_user.uid:
        raise PermissionDenied("Only the FPO lead administrator can authorise member farmers.")

    cleaned = identifier.strip()
    target_user = read_node(f"/users/{cleaned}")
    if not isinstance(target_user, dict):
        # Try username or email lookup via indexed/filtered query
        by_username = query_by_child("/users", "username", equal_to=cleaned.lower(), limit_to_first=1)
        if by_username:
            target_user = next(iter(by_username.values()))
        else:
            by_email = query_by_child("/users", "email", equal_to=cleaned.lower(), limit_to_first=1)
            if by_email:
                target_user = next(iter(by_email.values()))

    if not isinstance(target_user, dict):
        raise FirebaseValidationError(f"No user found matching '{identifier}'.")
    if target_user.get("role") != "farmer":
        raise FirebaseValidationError("Only accounts with role 'farmer' can be added as FPO farmer members.")
    if target_user.get("accountStatus") != "active":
        raise FirebaseValidationError("Target farmer account is not active.")

    farmer_uid = target_user["uid"]
    now = utc_now_iso()
    member_doc = {
        "schemaVersion": 1,
        "orgId": org_id,
        "uid": farmer_uid,
        "memberRole": member_role,
        "membershipStatus": "active",
        "joinedAt": now,
        "approvedByUid": operator_user.uid,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=operator_user.uid,
        actor_role=operator_user.role,
        action="organisation.member_authorised",
        target_entity="organisationMember",
        target_id=f"{org_id}/{farmer_uid}",
        summary=f"FPO {org_id} authorised farmer {farmer_uid} as {member_role}.",
        now_iso=now,
    )
    update_paths(
        {
            f"organisationMembers/{org_id}/{farmer_uid}": member_doc,
            f"users/{farmer_uid}/orgId": org_id,
            f"users/{farmer_uid}/updatedAt": now,
            f"publicProfiles/{farmer_uid}/orgId": org_id,
            f"publicProfiles/{farmer_uid}/orgName": org_doc.get("orgName"),
            f"publicProfiles/{farmer_uid}/updatedAt": now,
            audit_path: audit_doc,
        }
    )
    return member_doc


def _validate_catalogue_references(data: dict[str, Any], farmer_uid: str) -> dict[str, Any]:
    """Verify crop, variety, unit, grade, and optional farm exist and belong together."""
    crop = get_crop(data["cropId"])
    if not crop or not crop.get("isActive", True):
        raise FirebaseValidationError(f"Crop '{data['cropId']}' does not exist or is inactive.")

    variety = get_variety(data["varietyId"])
    if not variety or not variety.get("isActive", True):
        raise FirebaseValidationError(f"Variety '{data['varietyId']}' does not exist or is inactive.")
    if variety.get("cropId") != crop["cropId"]:
        raise FirebaseValidationError(
            f"Variety '{variety['varietyId']}' does not belong to crop '{crop['cropId']}'."
        )

    unit = get_unit(data["unitId"])
    if not unit or not unit.get("isActive", True):
        raise FirebaseValidationError(f"Unit '{data['unitId']}' does not exist or is inactive.")

    grade = get_quality_grade(data["gradeId"])
    if not grade or not grade.get("isActive", True):
        raise FirebaseValidationError(f"Quality grade '{data['gradeId']}' does not exist or is inactive.")

    farm_id = data.get("farmId")
    if farm_id:
        farm_doc = read_node(f"/farms/{farm_id}")
        if not isinstance(farm_doc, dict) or farm_doc.get("farmerUid") != farmer_uid:
            raise FirebaseValidationError("Selected farm does not exist or does not belong to this farmer.")

    return {"crop": crop, "variety": variety, "unit": unit, "grade": grade}


def _listing_index_updates(
    listing_doc: dict[str, Any],
    old_listing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build atomic multi-path index updates (and clean stale keys if crop/district changed)."""
    lid = listing_doc["listingId"]
    farmer_uid = listing_doc["farmerUid"]
    crop_id = listing_doc["cropId"]
    district_key = f"{listing_doc['stateCode']}_{listing_doc['districtSlug']}"
    org_id = listing_doc.get("orgId")

    updates: dict[str, Any] = {
        f"listings/{lid}": listing_doc,
        f"indexes/listingsByFarmer/{farmer_uid}/{lid}": {
            "listingStatus": listing_doc["listingStatus"],
            "cropName": listing_doc["cropName"],
            "availableQuantity": listing_doc["availableQuantity"],
            "unitCode": listing_doc["unitCode"],
            "askingPricePerUnitPaise": listing_doc["askingPricePerUnitPaise"],
            "updatedAt": listing_doc["updatedAt"],
        },
        f"indexes/listingsByCrop/{crop_id}/{lid}": {
            "listingStatus": listing_doc["listingStatus"],
            "stateCode": listing_doc["stateCode"],
            "districtName": listing_doc["districtName"],
            "availableQuantity": listing_doc["availableQuantity"],
            "unitCode": listing_doc["unitCode"],
            "askingPricePerUnitPaise": listing_doc["askingPricePerUnitPaise"],
            "createdAt": listing_doc["createdAt"],
        },
        f"indexes/listingsByDistrict/{district_key}/{lid}": {
            "listingStatus": listing_doc["listingStatus"],
            "cropId": crop_id,
            "cropName": listing_doc["cropName"],
            "availableQuantity": listing_doc["availableQuantity"],
            "unitCode": listing_doc["unitCode"],
            "askingPricePerUnitPaise": listing_doc["askingPricePerUnitPaise"],
            "createdAt": listing_doc["createdAt"],
        },
    }

    if org_id:
        updates[f"indexes/listingsByOrg/{org_id}/{lid}"] = {
            "farmerUid": farmer_uid,
            "listingStatus": listing_doc["listingStatus"],
            "cropName": listing_doc["cropName"],
            "availableQuantity": listing_doc["availableQuantity"],
            "unitCode": listing_doc["unitCode"],
            "askingPricePerUnitPaise": listing_doc["askingPricePerUnitPaise"],
            "updatedAt": listing_doc["updatedAt"],
        }

    # Clean stale index keys if crop or district changed during edit
    if old_listing:
        old_crop_id = old_listing.get("cropId")
        if old_crop_id and old_crop_id != crop_id:
            updates[f"indexes/listingsByCrop/{old_crop_id}/{lid}"] = None
        old_district_key = f"{old_listing.get('stateCode')}_{old_listing.get('districtSlug')}"
        if old_district_key != district_key:
            updates[f"indexes/listingsByDistrict/{old_district_key}/{lid}"] = None

    return updates


def assert_can_manage_listing(user, listing_doc: dict[str, Any]) -> None:
    """Server-side ownership and FPO representation guard."""
    if user.role == "admin":
        return
    if user.role == "farmer":
        if listing_doc.get("farmerUid") != user.uid:
            raise PermissionDenied("You do not have permission to access another farmer's listing.")
        return
    if user.role == "fpo_operator":
        org_id = verify_fpo_operator_for_farmer(user, listing_doc.get("farmerUid", ""))
        if listing_doc.get("orgId") != org_id:
            raise PermissionDenied("This listing does not belong to your FPO organisation.")
        return
    raise PermissionDenied("Your role is not permitted to manage produce listings.")


def create_listing(actor_user, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Create a produce listing and update all secondary RTDB indexes atomically."""
    if actor_user.role == "farmer":
        farmer_uid = actor_user.uid
        farmer_user = read_node(f"/users/{farmer_uid}") or {}
        org_id = farmer_user.get("orgId") or actor_user.org_id
        action_name = "listing.created"
    elif actor_user.role == "fpo_operator":
        farmer_uid = (validated_data.get("farmerUid") or "").strip()
        if not farmer_uid:
            raise FirebaseValidationError("FPO operators must specify an authorised farmerUid.")
        org_id = verify_fpo_operator_for_farmer(actor_user, farmer_uid)
        action_name = "listing.fpo_created"
    else:
        raise PermissionDenied("Only farmers or authorised FPO operators can create listings.")

    refs = _validate_catalogue_references(validated_data, farmer_uid=farmer_uid)
    now = utc_now_iso()
    listing_id = generate_id("lst")
    state_code = validated_data["stateCode"]
    district_name = validated_data["districtName"]
    district_slug = make_district_slug(district_name)
    status_val = validated_data["listingStatus"]
    total_qty = validated_data["totalQuantity"]

    listing_doc = {
        "schemaVersion": 1,
        "listingId": listing_id,
        "farmerUid": farmer_uid,
        "orgId": org_id,
        "farmId": validated_data.get("farmId"),
        "cropId": refs["crop"]["cropId"],
        "cropName": refs["crop"]["cropName"],
        "varietyId": refs["variety"]["varietyId"],
        "varietyName": refs["variety"]["varietyName"],
        "gradeId": refs["grade"]["gradeId"],
        "gradeCode": refs["grade"]["gradeCode"],
        "title": validated_data["title"],
        "description": validated_data.get("description", ""),
        "totalQuantity": total_qty,
        "availableQuantity": total_qty,
        "reservedQuantity": 0,
        "unitId": refs["unit"]["unitId"],
        "unitCode": refs["unit"]["unitCode"],
        "askingPricePerUnitPaise": validated_data["askingPricePerUnitPaise"],
        "minAcceptablePricePerUnitPaise": validated_data.get("minAcceptablePricePerUnitPaise"),
        "currency": "INR",
        "stateCode": state_code,
        "stateName": STATE_NAMES[state_code],
        "districtName": district_name,
        "districtSlug": district_slug,
        "pickupLocationSummary": validated_data["pickupLocationSummary"],
        "nearestMandiId": validated_data.get("nearestMandiId"),
        "harvestDate": validated_data["harvestDate"].strftime("%Y-%m-%d"),
        "listingStatus": status_val,
        "cropStatusKey": f"{refs['crop']['cropId']}#{status_val}",
        "districtStatusKey": f"{state_code}_{district_slug}#{status_val}",
        "activeOfferCount": 0,
        "expiresAt": validated_data.get("expiresAt") or _default_expires_at(now),
        "createdAt": now,
        "updatedAt": now,
    }

    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action=action_name,
        target_entity="listing",
        target_id=listing_id,
        summary=f"Created listing '{listing_doc['title']}' ({total_qty} {listing_doc['unitCode']}) for farmer {farmer_uid}.",
        now_iso=now,
    )
    updates = _listing_index_updates(listing_doc)
    updates[audit_path] = audit_doc
    update_paths(updates)
    return listing_doc


def get_listing_for_user(user, listing_id: str) -> dict[str, Any] | None:
    listing_doc = read_node(f"/listings/{listing_id}")
    if not isinstance(listing_doc, dict):
        return None
    assert_can_manage_listing(user, listing_doc)
    return listing_doc


def list_listings_for_user(user) -> list[dict[str, Any]]:
    """Fetch listings scoped to the user's role via secondary RTDB indexes."""
    if user.role == "farmer":
        idx = read_node(f"/indexes/listingsByFarmer/{user.uid}") or {}
        listing_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "fpo_operator":
        org_id = user.org_id or (read_node(f"/users/{user.uid}") or {}).get("orgId")
        if not org_id:
            return []
        idx = read_node(f"/indexes/listingsByOrg/{org_id}") or {}
        listing_ids = list(idx.keys()) if isinstance(idx, dict) else []
    elif user.role == "admin":
        all_listings = read_node("/listings") or {}
        items = [v for v in all_listings.values() if isinstance(v, dict)] if isinstance(all_listings, dict) else []
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items
    else:
        raise PermissionDenied("Your role cannot list seller produce records here.")

    results = []
    for lid in listing_ids:
        doc = read_node(f"/listings/{lid}")
        if isinstance(doc, dict):
            if user.role == "fpo_operator":
                # Filter strictly to active members if membership was revoked
                try:
                    assert_can_manage_listing(user, doc)
                except PermissionDenied:
                    continue
            results.append(doc)
    results.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return results


def edit_listing(actor_user, listing_id: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Update permitted listing fields while preserving ownership and system counters."""
    old_doc = get_listing_for_user(actor_user, listing_id)
    if old_doc is None:
        raise FirebaseValidationError("Listing not found.")

    if old_doc.get("listingStatus") not in EDIT_ALLOWED_FROM:
        raise FirebaseValidationError(
            f"Cannot edit a listing with status '{old_doc.get('listingStatus')}'."
        )

    reserved_qty = int(old_doc.get("reservedQuantity", 0))
    new_total_qty = validated_data["totalQuantity"]
    if new_total_qty < reserved_qty:
        raise FirebaseValidationError(
            f"Total quantity ({new_total_qty}) cannot be less than already reserved quantity ({reserved_qty})."
        )

    refs = _validate_catalogue_references(validated_data, farmer_uid=old_doc["farmerUid"])
    now = utc_now_iso()
    state_code = validated_data["stateCode"]
    district_name = validated_data["districtName"]
    district_slug = make_district_slug(district_name)
    status_val = old_doc["listingStatus"]

    updated_doc = dict(old_doc)
    updated_doc.update(
        {
            "farmId": validated_data.get("farmId"),
            "cropId": refs["crop"]["cropId"],
            "cropName": refs["crop"]["cropName"],
            "varietyId": refs["variety"]["varietyId"],
            "varietyName": refs["variety"]["varietyName"],
            "gradeId": refs["grade"]["gradeId"],
            "gradeCode": refs["grade"]["gradeCode"],
            "title": validated_data["title"],
            "description": validated_data.get("description", ""),
            "totalQuantity": new_total_qty,
            "availableQuantity": new_total_qty - reserved_qty,
            "unitId": refs["unit"]["unitId"],
            "unitCode": refs["unit"]["unitCode"],
            "askingPricePerUnitPaise": validated_data["askingPricePerUnitPaise"],
            "minAcceptablePricePerUnitPaise": validated_data.get("minAcceptablePricePerUnitPaise"),
            "stateCode": state_code,
            "stateName": STATE_NAMES[state_code],
            "districtName": district_name,
            "districtSlug": district_slug,
            "pickupLocationSummary": validated_data["pickupLocationSummary"],
            "nearestMandiId": validated_data.get("nearestMandiId"),
            "harvestDate": validated_data["harvestDate"].strftime("%Y-%m-%d"),
            "cropStatusKey": f"{refs['crop']['cropId']}#{status_val}",
            "districtStatusKey": f"{state_code}_{district_slug}#{status_val}",
            "expiresAt": validated_data.get("expiresAt") or old_doc["expiresAt"],
            "updatedAt": now,
        }
    )

    action_name = "listing.fpo_updated" if actor_user.role == "fpo_operator" else "listing.updated"
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action=action_name,
        target_entity="listing",
        target_id=listing_id,
        summary=f"Updated listing {listing_id} ({updated_doc['title']}).",
        now_iso=now,
    )
    updates = _listing_index_updates(updated_doc, old_listing=old_doc)
    updates[audit_path] = audit_doc
    update_paths(updates)
    return updated_doc


def transition_listing_status(actor_user, listing_id: str, action: str) -> dict[str, Any]:
    """Transition a listing through validated state-machine actions: pause, activate, close."""
    old_doc = get_listing_for_user(actor_user, listing_id)
    if old_doc is None:
        raise FirebaseValidationError("Listing not found.")

    current_status = old_doc.get("listingStatus", "")
    available_qty = int(old_doc.get("availableQuantity", 0))
    reserved_qty = int(old_doc.get("reservedQuantity", 0))

    if action == "pause":
        new_status = resolve_pause_status(current_status)
    elif action == "activate":
        new_status = resolve_activate_status(current_status, available_qty, reserved_qty)
    elif action == "close":
        new_status = resolve_close_status(current_status)
    else:
        raise FirebaseValidationError(f"Unsupported listing status action '{action}'.")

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

    prefix = "listing.fpo_" if actor_user.role == "fpo_operator" else "listing."
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_user.uid,
        actor_role=actor_user.role,
        action=f"{prefix}{action}d",
        target_entity="listing",
        target_id=listing_id,
        summary=f"Transitioned listing {listing_id} from '{current_status}' to '{new_status}'.",
        now_iso=now,
    )
    updates = _listing_index_updates(updated_doc, old_listing=old_doc)
    updates[audit_path] = audit_doc
    update_paths(updates)
    return updated_doc

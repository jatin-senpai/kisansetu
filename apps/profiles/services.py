"""RTDB read/write services for Farmer, Buyer, and Transporter profiles."""

from __future__ import annotations

from typing import Any

from apps.accounts.constants import STATE_NAMES
from apps.accounts.services import _audit_payload, build_public_display_name
from services.firebase.rtdb import generate_id, read_node, update_paths, utc_now_iso


def get_farmer_profile_bundle(uid: str) -> dict[str, Any]:
    """Read `/users/{uid}`, `/publicProfiles/{uid}`, and `/farmerProfiles/{uid}`."""
    user_doc = read_node(f"/users/{uid}") or {}
    public_doc = read_node(f"/publicProfiles/{uid}") or {}
    farmer_doc = read_node(f"/farmerProfiles/{uid}")
    is_complete = bool(
        isinstance(farmer_doc, dict)
        and farmer_doc.get("totalCultivatedAcres", 0) > 0
    )
    return {
        "user": user_doc,
        "publicProfile": public_doc,
        "farmerProfile": farmer_doc or {},
        "isComplete": is_complete,
    }


def upsert_farmer_profile(uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Atomically create or update `/farmerProfiles/{uid}`, `/users/{uid}`, and `/publicProfiles/{uid}`."""
    now = utc_now_iso()
    existing_user = read_node(f"/users/{uid}") or {}
    existing_farmer = read_node(f"/farmerProfiles/{uid}") or {}

    full_name = validated_data["fullName"]
    display_name = build_public_display_name(full_name)
    state_code = validated_data["stateCode"]
    state_name = STATE_NAMES[state_code]
    district_name = validated_data["districtName"]
    payout_masked = validated_data.get("payoutAccountMasked") or None
    payout_status = "pending" if payout_masked else existing_farmer.get("payoutMethodStatus", "not_configured")

    farmer_doc = {
        "schemaVersion": 1,
        "uid": uid,
        "orgId": existing_user.get("orgId"),
        "primaryCropIds": validated_data.get("primaryCropIds") or {},
        "preferredMandiIds": validated_data.get("preferredMandiIds") or {},
        "totalFarmsCount": validated_data["totalFarmsCount"],
        "totalCultivatedAcres": validated_data["totalCultivatedAcres"],
        "payoutMethodStatus": payout_status,
        "payoutAccountMasked": payout_masked,
        "kycVerificationId": existing_farmer.get("kycVerificationId"),
        "verificationStatus": existing_farmer.get("verificationStatus", "unverified"),
        "createdAt": existing_farmer.get("createdAt") or now,
        "updatedAt": now,
    }

    audit_path, audit_doc = _audit_payload(
        actor_uid=uid,
        actor_role=actor_role,
        action="profile.farmer_updated",
        target_entity="farmerProfile",
        target_id=uid,
        summary=f"Updated farmer profile ({state_code}/{district_name}).",
        now_iso=now,
    )

    update_paths(
        {
            f"farmerProfiles/{uid}": farmer_doc,
            f"users/{uid}/fullName": full_name,
            f"users/{uid}/phoneNumber": validated_data["phoneNumber"],
            f"users/{uid}/stateCode": state_code,
            f"users/{uid}/districtName": district_name,
            f"users/{uid}/preferredLanguage": validated_data["preferredLanguage"],
            f"users/{uid}/updatedAt": now,
            f"publicProfiles/{uid}/displayName": display_name,
            f"publicProfiles/{uid}/stateCode": state_code,
            f"publicProfiles/{uid}/stateName": state_name,
            f"publicProfiles/{uid}/districtName": district_name,
            f"publicProfiles/{uid}/updatedAt": now,
            audit_path: audit_doc,
        }
    )
    return get_farmer_profile_bundle(uid)


def get_buyer_profile_bundle(uid: str) -> dict[str, Any]:
    """Read `/users/{uid}`, `/publicProfiles/{uid}`, and `/buyerProfiles/{uid}`."""
    user_doc = read_node(f"/users/{uid}") or {}
    public_doc = read_node(f"/publicProfiles/{uid}") or {}
    buyer_doc = read_node(f"/buyerProfiles/{uid}")
    is_complete = bool(isinstance(buyer_doc, dict) and buyer_doc.get("businessName"))
    return {
        "user": user_doc,
        "publicProfile": public_doc,
        "buyerProfile": buyer_doc or {},
        "isComplete": is_complete,
    }


def upsert_buyer_profile(uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Atomically create or update `/buyerProfiles/{uid}`, `/users/{uid}`, and `/publicProfiles/{uid}`."""
    now = utc_now_iso()
    existing_buyer = read_node(f"/buyerProfiles/{uid}") or {}

    full_name = validated_data["fullName"]
    display_name = build_public_display_name(full_name)
    state_code = validated_data["stateCode"]
    state_name = STATE_NAMES[state_code]
    district_name = validated_data["districtName"]

    buyer_doc = {
        "schemaVersion": 1,
        "uid": uid,
        "businessName": validated_data["businessName"],
        "buyerType": validated_data["buyerType"],
        "gstinMasked": validated_data.get("gstinMasked") or None,
        "mandiLicenseNumber": validated_data.get("mandiLicenseNumber") or None,
        "registeredStateCode": validated_data["registeredStateCode"],
        "registeredDistrictName": validated_data["registeredDistrictName"],
        "operatingStates": validated_data["operatingStates"],
        "preferredCropIds": validated_data.get("preferredCropIds") or {},
        "kycVerificationId": existing_buyer.get("kycVerificationId"),
        "verificationStatus": existing_buyer.get("verificationStatus", "unverified"),
        "createdAt": existing_buyer.get("createdAt") or now,
        "updatedAt": now,
    }

    audit_path, audit_doc = _audit_payload(
        actor_uid=uid,
        actor_role=actor_role,
        action="profile.buyer_updated",
        target_entity="buyerProfile",
        target_id=uid,
        summary=f"Updated buyer profile for {validated_data['businessName']}.",
        now_iso=now,
    )

    update_paths(
        {
            f"buyerProfiles/{uid}": buyer_doc,
            f"users/{uid}/fullName": full_name,
            f"users/{uid}/phoneNumber": validated_data["phoneNumber"],
            f"users/{uid}/stateCode": state_code,
            f"users/{uid}/districtName": district_name,
            f"users/{uid}/preferredLanguage": validated_data["preferredLanguage"],
            f"users/{uid}/updatedAt": now,
            f"publicProfiles/{uid}/displayName": display_name,
            f"publicProfiles/{uid}/stateCode": state_code,
            f"publicProfiles/{uid}/stateName": state_name,
            f"publicProfiles/{uid}/districtName": district_name,
            f"publicProfiles/{uid}/updatedAt": now,
            audit_path: audit_doc,
        }
    )
    return get_buyer_profile_bundle(uid)


def get_transporter_profile_bundle(uid: str) -> dict[str, Any]:
    """Read `/users/{uid}`, `/publicProfiles/{uid}`, and latest driving_license_rc verification."""
    user_doc = read_node(f"/users/{uid}") or {}
    public_doc = read_node(f"/publicProfiles/{uid}") or {}
    ver_index = read_node(f"/indexes/verificationsByOwner/{uid}") or {}

    license_verification = {}
    if isinstance(ver_index, dict):
        for ver_id in ver_index.keys():
            rec = read_node(f"/verificationRecords/{ver_id}")
            if isinstance(rec, dict) and rec.get("documentType") == "driving_license_rc":
                license_verification = rec
                break

    is_complete = bool(
        user_doc.get("phoneNumber")
        and user_doc.get("districtName")
        and license_verification.get("documentRefMasked")
    )
    return {
        "user": user_doc,
        "publicProfile": public_doc,
        "licenseVerification": license_verification,
        "isComplete": is_complete,
    }


def upsert_transporter_profile(uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Update `/users/{uid}`, `/publicProfiles/{uid}`, and optional `/verificationRecords/{id}`."""
    now = utc_now_iso()
    full_name = validated_data["fullName"]
    display_name = build_public_display_name(full_name)
    state_code = validated_data["stateCode"]
    state_name = STATE_NAMES[state_code]
    district_name = validated_data["districtName"]

    updates: dict[str, Any] = {
        f"users/{uid}/fullName": full_name,
        f"users/{uid}/phoneNumber": validated_data["phoneNumber"],
        f"users/{uid}/stateCode": state_code,
        f"users/{uid}/districtName": district_name,
        f"users/{uid}/preferredLanguage": validated_data["preferredLanguage"],
        f"users/{uid}/updatedAt": now,
        f"publicProfiles/{uid}/displayName": display_name,
        f"publicProfiles/{uid}/stateCode": state_code,
        f"publicProfiles/{uid}/stateName": state_name,
        f"publicProfiles/{uid}/districtName": district_name,
        f"publicProfiles/{uid}/updatedAt": now,
    }

    dl_masked = validated_data.get("drivingLicenseMasked")
    if dl_masked:
        existing_bundle = get_transporter_profile_bundle(uid)
        existing_ver = existing_bundle.get("licenseVerification") or {}
        ver_id = existing_ver.get("verificationId") or generate_id("ver")
        updates[f"verificationRecords/{ver_id}"] = {
            "schemaVersion": 1,
            "verificationId": ver_id,
            "subjectType": "transporter",
            "subjectId": uid,
            "ownerUid": uid,
            "documentType": "driving_license_rc",
            "documentRefMasked": dl_masked,
            "verificationStatus": "pending",
            "submittedAt": existing_ver.get("submittedAt") or now,
            "reviewedByUid": None,
            "reviewedAt": None,
            "rejectionReason": None,
            "updatedAt": now,
        }
        updates[f"indexes/verificationsByOwner/{uid}/{ver_id}"] = True

    audit_path, audit_doc = _audit_payload(
        actor_uid=uid,
        actor_role=actor_role,
        action="profile.transporter_updated",
        target_entity="user",
        target_id=uid,
        summary=f"Updated transporter profile ({state_code}/{district_name}).",
        now_iso=now,
    )
    updates[audit_path] = audit_doc
    update_paths(updates)
    return get_transporter_profile_bundle(uid)

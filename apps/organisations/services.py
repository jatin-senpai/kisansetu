"""RTDB services for FPO organisation creation, editing, and ownership enforcement."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied

from apps.accounts.constants import STATE_NAMES
from apps.accounts.services import _audit_payload
from services.firebase.rtdb import generate_id, read_node, update_paths, utc_now_iso


def get_fpo_bundle_for_operator(uid: str) -> dict[str, Any]:
    """Load the FPO operator's `/users/{uid}` and linked `/organisations/{orgId}`."""
    user_doc = read_node(f"/users/{uid}") or {}
    public_doc = read_node(f"/publicProfiles/{uid}") or {}
    org_id = user_doc.get("orgId")
    org_doc = read_node(f"/organisations/{org_id}") if org_id else None
    is_complete = bool(isinstance(org_doc, dict) and org_doc.get("orgName"))
    return {
        "user": user_doc,
        "publicProfile": public_doc,
        "organisation": org_doc or {},
        "isComplete": is_complete,
    }


def upsert_fpo_organisation(uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """
    Create or update an FPO operator's organisation atomically across:
    `/organisations/{orgId}`, `/organisationMembers/{orgId}/{uid}`,
    `/users/{uid}/orgId`, `/publicProfiles/{uid}`, and `/auditEvents`.
    """
    now = utc_now_iso()
    user_doc = read_node(f"/users/{uid}") or {}
    existing_org_id = user_doc.get("orgId")
    existing_org = read_node(f"/organisations/{existing_org_id}") if existing_org_id else None

    if isinstance(existing_org, dict):
        if actor_role != "admin" and existing_org.get("leadAdminUid") != uid:
            raise PermissionDenied("Only the FPO lead administrator can update this organisation.")
        org_id = existing_org_id
    else:
        org_id = generate_id("org")

    state_code = validated_data["stateCode"]
    state_name = STATE_NAMES[state_code]
    org_name = validated_data["orgName"]

    org_doc = {
        "schemaVersion": 1,
        "orgId": org_id,
        "orgName": org_name,
        "orgType": validated_data["orgType"],
        "registrationNumber": validated_data["registrationNumber"],
        "stateCode": state_code,
        "stateName": state_name,
        "districtName": validated_data["districtName"],
        "blockName": validated_data.get("blockName") or "",
        "leadAdminUid": (existing_org or {}).get("leadAdminUid") or uid,
        "contactPhoneMasked": validated_data["contactPhoneMasked"],
        "memberCount": validated_data["memberCount"],
        "verificationId": (existing_org or {}).get("verificationId"),
        "verificationStatus": (existing_org or {}).get("verificationStatus", "unverified"),
        "accountStatus": (existing_org or {}).get("accountStatus", "active"),
        "createdAt": (existing_org or {}).get("createdAt") or now,
        "updatedAt": now,
    }

    member_doc = {
        "schemaVersion": 1,
        "orgId": org_id,
        "uid": uid,
        "memberRole": "president",
        "membershipStatus": "active",
        "joinedAt": (existing_org or {}).get("createdAt") or now,
        "approvedByUid": uid,
        "updatedAt": now,
    }

    audit_path, audit_doc = _audit_payload(
        actor_uid=uid,
        actor_role=actor_role,
        action="organisation.fpo_updated",
        target_entity="organisation",
        target_id=org_id,
        summary=f"Saved FPO organisation '{org_name}' ({state_code}/{validated_data['districtName']}).",
        now_iso=now,
    )

    update_paths(
        {
            f"organisations/{org_id}": org_doc,
            f"organisationMembers/{org_id}/{uid}": member_doc,
            f"users/{uid}/orgId": org_id,
            f"users/{uid}/updatedAt": now,
            f"publicProfiles/{uid}/orgId": org_id,
            f"publicProfiles/{uid}/orgName": org_name,
            f"publicProfiles/{uid}/updatedAt": now,
            audit_path: audit_doc,
        }
    )
    return get_fpo_bundle_for_operator(uid)

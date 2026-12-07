"""
Account registration, Firebase login, session creation, revocation, and audit logging.

All Firebase Auth and RTDB mutations happen here via services/firebase/.
Plaintext passwords are NEVER stored in RTDB, cookies, or audit logs.
"""

from __future__ import annotations

import uuid
from typing import Any

from services.firebase.auth_client import (
    create_firebase_user,
    create_session_cookie,
    delete_firebase_user,
    exchange_custom_token_for_id_token,
    mint_custom_token,
    revoke_user_tokens,
    set_role_claims,
    sign_in_with_password,
    verify_id_token,
)
from services.firebase.exceptions import (
    FirebaseAuthError,
    FirebaseConflictError,
    FirebaseValidationError,
)
from services.firebase.rtdb import (
    generate_id,
    query_by_child,
    read_node,
    update_paths,
    utc_now_iso,
    utc_year_month,
)

from .constants import SESSION_COOKIE_MAX_AGE_SECONDS, SESSION_COOKIE_NAME, STATE_NAMES
from .principal import AuthenticatedUser


def build_public_display_name(full_name: str) -> str:
    """Derive a privacy-safe display name (e.g., 'Gurpreet Singh G.') from fullName."""
    parts = full_name.strip().split()
    if len(parts) <= 1:
        return parts[0][:80] if parts else "KisanSetu User"
    return f"{' '.join(parts[:-1])} {parts[-1][0].upper()}."[:80]


def _audit_payload(
    actor_uid: str,
    actor_role: str,
    action: str,
    target_entity: str,
    target_id: str,
    summary: str,
    outcome: str = "success",
    now_iso: str | None = None,
) -> tuple[str, dict[str, Any]]:
    now = now_iso or utc_now_iso()
    year_month = utc_year_month(now)
    event_id = generate_id("aud")
    path = f"auditEvents/{year_month}/{event_id}"
    record = {
        "schemaVersion": 1,
        "eventId": event_id,
        "actorUid": actor_uid,
        "actorRole": actor_role,
        "action": action,
        "targetEntity": target_entity,
        "targetId": target_id,
        "outcome": outcome,
        "requestId": f"req_{uuid.uuid4().hex[:10]}",
        "summary": summary[:400],
        "createdAt": now,
    }
    return path, record


def load_authenticated_user(uid: str, auth_method: str = "session_cookie") -> AuthenticatedUser | None:
    """Load an AuthenticatedUser principal from `/users/{uid}` and `/publicProfiles/{uid}`."""
    user_record = read_node(f"/users/{uid}")
    if not isinstance(user_record, dict):
        return None
    public_record = read_node(f"/publicProfiles/{uid}") or {}
    return AuthenticatedUser(
        uid=uid,
        email=user_record.get("email") or "",
        role=user_record.get("role", ""),
        account_status=user_record.get("accountStatus", "pending_activation"),
        verification_status=user_record.get("verificationStatus", "unverified"),
        full_name=user_record.get("fullName", ""),
        display_name=public_record.get("displayName") or build_public_display_name(user_record.get("fullName", "")),
        state_code=user_record.get("stateCode", "PB"),
        district_name=user_record.get("districtName", ""),
        username=user_record.get("username", ""),
        phone_number=user_record.get("phoneNumber", ""),
        preferred_language=user_record.get("preferredLanguage", "en"),
        org_id=user_record.get("orgId"),
        auth_method=auth_method,
    )


def register_user(validated_data: dict[str, Any]) -> dict[str, Any]:
    """
    Create a Firebase Auth account, set role claims, write `/users/{uid}` &
    `/publicProfiles/{uid}` atomically, exchange a custom token for an ID token,
    and mint an HTTP-only Firebase Session Cookie.
    """
    username = validated_data["username"]
    existing = query_by_child("/users", "username", equal_to=username, limit_to_first=1)
    if existing:
        raise FirebaseConflictError("This username is already taken. Please choose another.")

    now = utc_now_iso()
    full_name = validated_data["fullName"]
    display_name = build_public_display_name(full_name)
    role = validated_data["role"]
    state_code = validated_data["stateCode"]
    state_name = STATE_NAMES[state_code]
    district_name = validated_data["districtName"]

    fb_user = create_firebase_user(
        email=validated_data["email"],
        password=validated_data["password"],
        display_name=display_name,
    )
    uid = fb_user.uid

    try:
        set_role_claims(uid, role=role)

        user_doc = {
            "schemaVersion": 1,
            "uid": uid,
            "username": username,
            "fullName": full_name,
            "role": role,
            "accountStatus": "active",
            "phoneNumber": validated_data["phoneNumber"],
            "email": validated_data["email"],
            "preferredLanguage": validated_data.get("preferredLanguage", "en"),
            "stateCode": state_code,
            "districtName": district_name,
            "orgId": None,
            "verificationStatus": "unverified",
            "lastLoginAt": now,
            "createdAt": now,
            "updatedAt": now,
        }
        public_doc = {
            "schemaVersion": 1,
            "uid": uid,
            "displayName": display_name,
            "role": role,
            "stateCode": state_code,
            "stateName": state_name,
            "districtName": district_name,
            "orgId": None,
            "orgName": None,
            "verificationBadge": "unverified",
            "avatarUrl": None,
            "completedOrdersCount": 0,
            "updatedAt": now,
        }
        audit_path, audit_doc = _audit_payload(
            actor_uid=uid,
            actor_role=role,
            action="auth.registered",
            target_entity="user",
            target_id=uid,
            summary=f"Registered new {role} account ({state_code}/{district_name}).",
            now_iso=now,
        )

        update_paths(
            {
                f"users/{uid}": user_doc,
                f"publicProfiles/{uid}": public_doc,
                audit_path: audit_doc,
            }
        )

        # Custom token -> exchanged via Identity Toolkit for an ID token -> session cookie
        custom_token = mint_custom_token(uid, additional_claims={"role": role})
        exchange_payload = exchange_custom_token_for_id_token(custom_token)
        id_token = exchange_payload["idToken"]
        verify_id_token(id_token, check_revoked=True)
        session_cookie = create_session_cookie(id_token)
    except Exception:
        delete_firebase_user(uid)
        raise

    principal = load_authenticated_user(uid, auth_method="session_cookie")
    return {
        "user": principal,
        "session_cookie": session_cookie,
        "id_token": id_token,
    }


def login_with_credentials(email: str, password: str) -> dict[str, Any]:
    """Authenticate email + password via Firebase Auth and create an HTTP-only session cookie."""
    auth_payload = sign_in_with_password(email, password)
    id_token = auth_payload["idToken"]
    return exchange_id_token_for_session(id_token)


def exchange_id_token_for_session(id_token: str) -> dict[str, Any]:
    """Verify a Firebase ID token, check active account status, and mint a session cookie."""
    decoded = verify_id_token(id_token, check_revoked=True)
    uid = decoded.get("uid") or decoded.get("sub")
    if not uid:
        raise FirebaseAuthError("Token is missing UID.", code="missing_uid")

    principal = load_authenticated_user(uid, auth_method="session_cookie")
    if principal is None:
        raise FirebaseAuthError(
            "No KisanSetu profile record exists for this Firebase account.",
            code="profile_missing",
        )
    if principal.account_status != "active":
        raise FirebaseAuthError(
            f"Account is currently '{principal.account_status}'. Please contact support.",
            code="account_inactive",
        )

    now = utc_now_iso()
    audit_path, audit_doc = _audit_payload(
        actor_uid=uid,
        actor_role=principal.role,
        action="auth.login",
        target_entity="user",
        target_id=uid,
        summary=f"User {principal.role} signed in.",
        now_iso=now,
    )
    update_paths(
        {
            f"users/{uid}/lastLoginAt": now,
            f"users/{uid}/updatedAt": now,
            audit_path: audit_doc,
        }
    )

    session_cookie = create_session_cookie(id_token)
    return {
        "user": principal,
        "session_cookie": session_cookie,
        "id_token": id_token,
    }


def logout_user(user: AuthenticatedUser | None) -> None:
    """Revoke Firebase refresh tokens & session cookies and write an audit event."""
    if user is None:
        return
    revoke_user_tokens(user.uid)
    now = utc_now_iso()
    audit_path, audit_doc = _audit_payload(
        actor_uid=user.uid,
        actor_role=user.role,
        action="auth.logout",
        target_entity="user",
        target_id=user.uid,
        summary="User signed out and Firebase refresh tokens revoked.",
        now_iso=now,
    )
    update_paths({audit_path: audit_doc})


def attach_session_cookie(response, session_cookie: str, is_debug: bool) -> None:
    """Set the HTTP-only, SameSite=Lax Firebase session cookie on an HTTP response."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_cookie,
        max_age=SESSION_COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        secure=not is_debug,
        samesite="Lax",
        path="/",
    )


def clear_session_cookie(response) -> None:
    """Delete the HTTP-only session cookie on logout."""
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", samesite="Lax")

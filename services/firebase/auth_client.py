"""
Firebase Authentication helpers (Admin SDK + Identity Toolkit REST exchange).

Important architecture distinction:
- A Firebase CUSTOM TOKEN (`create_custom_token`) is ONLY a server-minted assertion
  and CANNOT be verified directly by `verify_id_token`.
- To sign in a user or issue a session cookie, a custom token or email+password
  MUST be exchanged with Firebase Auth (Identity Toolkit REST API or client SDK)
  for a genuine Firebase ID TOKEN, which Django then verifies via `verify_id_token`
  or converts into an HTTP-only Firebase Session Cookie (`create_session_cookie`).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import requests
from django.conf import settings
from firebase_admin import auth

from .client import get_firebase_app
from .exceptions import (
    FirebaseAuthError,
    FirebaseConflictError,
    FirebaseConnectionError,
    FirebaseNotConfiguredError,
)

IDENTITY_TOOLKIT_BASE = "https://identitytoolkit.googleapis.com/v1"
SESSION_COOKIE_TTL = timedelta(hours=24)


def _get_web_api_key() -> str:
    api_key = (getattr(settings, "FIREBASE_WEB_API_KEY", "") or "").strip()
    if not api_key:
        raise FirebaseNotConfiguredError(
            "FIREBASE_WEB_API_KEY is not configured. Required for Firebase Auth token exchange."
        )
    return api_key


def create_firebase_user(email: str, password: str, display_name: str) -> auth.UserRecord:
    """Create a user in Firebase Authentication (passwords are stored only by Firebase Auth)."""
    app = get_firebase_app()
    try:
        return auth.create_user(
            email=email,
            password=password,
            display_name=display_name,
            app=app,
        )
    except auth.EmailAlreadyExistsError as exc:
        raise FirebaseConflictError("An account with this email address already exists.") from exc
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError(f"Unable to create Firebase user: {exc}", code="create_user_failed") from exc


def delete_firebase_user(uid: str) -> None:
    """Rollback helper to delete a Firebase Auth user if atomic RTDB setup fails."""
    app = get_firebase_app()
    try:
        auth.delete_user(uid, app=app)
    except Exception:  # noqa: BLE001
        pass


def set_role_claims(uid: str, role: str, org_id: str | None = None) -> None:
    """Attach role and optional orgId custom claims to the Firebase Auth user."""
    app = get_firebase_app()
    claims: dict[str, Any] = {"role": role}
    if org_id:
        claims["orgId"] = org_id
    try:
        auth.set_custom_user_claims(uid, claims, app=app)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError(f"Unable to set user role claims: {exc}", code="claims_failed") from exc


def mint_custom_token(uid: str, additional_claims: dict[str, Any] | None = None) -> str:
    """Mint a short-lived Firebase custom token (must be exchanged for an ID token)."""
    app = get_firebase_app()
    try:
        token_bytes = auth.create_custom_token(uid, developer_claims=additional_claims, app=app)
        return token_bytes.decode("utf-8") if isinstance(token_bytes, bytes) else str(token_bytes)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError(f"Unable to mint custom token: {exc}", code="custom_token_failed") from exc


def exchange_custom_token_for_id_token(custom_token: str) -> dict[str, Any]:
    """Exchange a Firebase custom token for a verified Firebase ID token via Identity Toolkit."""
    api_key = _get_web_api_key()
    url = f"{IDENTITY_TOOLKIT_BASE}/accounts:signInWithCustomToken?key={api_key}"
    try:
        resp = requests.post(
            url,
            json={"token": custom_token, "returnSecureToken": True},
            timeout=10,
        )
    except requests.RequestException as exc:
        raise FirebaseConnectionError(f"Firebase token exchange request failed: {exc}") from exc

    data = resp.json() if resp.content else {}
    if resp.status_code != 200 or "idToken" not in data:
        message = data.get("error", {}).get("message", "TOKEN_EXCHANGE_FAILED")
        raise FirebaseAuthError(f"Custom token exchange failed: {message}", code=message)
    return data


def sign_in_with_password(email: str, password: str) -> dict[str, Any]:
    """Verify email + password strictly via Firebase Identity Toolkit and return ID token payload."""
    api_key = _get_web_api_key()
    url = f"{IDENTITY_TOOLKIT_BASE}/accounts:signInWithPassword?key={api_key}"
    try:
        resp = requests.post(
            url,
            json={"email": email, "password": password, "returnSecureToken": True},
            timeout=10,
        )
    except requests.RequestException as exc:
        raise FirebaseConnectionError(f"Firebase sign-in request failed: {exc}") from exc

    data = resp.json() if resp.content else {}
    if resp.status_code != 200 or "idToken" not in data:
        error_code = data.get("error", {}).get("message", "INVALID_CREDENTIALS")
        raise FirebaseAuthError("Invalid email or password.", code=error_code)
    return data


def verify_id_token(id_token: str, check_revoked: bool = True) -> dict[str, Any]:
    """Verify a Firebase ID token and return its decoded claims."""
    app = get_firebase_app()
    try:
        return auth.verify_id_token(id_token, app=app, check_revoked=check_revoked)
    except auth.RevokedIdTokenError as exc:
        raise FirebaseAuthError("Authentication token has been revoked.", code="token_revoked") from exc
    except auth.ExpiredIdTokenError as exc:
        raise FirebaseAuthError("Authentication token has expired.", code="token_expired") from exc
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError("Invalid authentication token.", code="invalid_token") from exc


def create_session_cookie(id_token: str, expires_in: timedelta = SESSION_COOKIE_TTL) -> str:
    """Exchange a valid Firebase ID token for an HTTP-only Firebase Session Cookie."""
    app = get_firebase_app()
    try:
        return auth.create_session_cookie(id_token, expires_in=expires_in, app=app)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError(
            f"Unable to create Firebase session cookie: {exc}",
            code="session_cookie_create_failed",
        ) from exc


def verify_session_cookie(session_cookie: str, check_revoked: bool = True) -> dict[str, Any]:
    """Verify a Firebase Session Cookie, rejecting expired or revoked cookies."""
    app = get_firebase_app()
    try:
        return auth.verify_session_cookie(session_cookie, check_revoked=check_revoked, app=app)
    except auth.RevokedSessionCookieError as exc:
        raise FirebaseAuthError("Session has been revoked. Please sign in again.", code="session_revoked") from exc
    except auth.ExpiredSessionCookieError as exc:
        raise FirebaseAuthError("Session has expired. Please sign in again.", code="session_expired") from exc
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError("Invalid session cookie.", code="invalid_session") from exc


def revoke_user_tokens(uid: str) -> None:
    """Revoke all refresh tokens & active session cookies for `uid` on logout."""
    app = get_firebase_app()
    try:
        auth.revoke_refresh_tokens(uid, app=app)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseAuthError(f"Failed to revoke user sessions: {exc}", code="revoke_failed") from exc

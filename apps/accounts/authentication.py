"""DRF Authentication backend supporting Firebase ID Bearer Tokens and Session Cookies."""

from __future__ import annotations

from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import authentication, exceptions

from services.firebase.auth_client import verify_id_token
from services.firebase.exceptions import FirebaseAuthError, FirebaseServiceError

from .services import load_authenticated_user


def _enforce_csrf(request) -> None:
    """Enforce Django CSRF validation for cookie-authenticated DRF requests."""
    check = CsrfViewMiddleware(lambda req: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF Failed: {reason}")


class FirebaseDRFAuthentication(authentication.BaseAuthentication):
    """
    Authenticate DRF requests using either:
    1. `Authorization: Bearer <Firebase ID Token>` (stateless API clients, no CSRF needed)
    2. `request.firebase_user` from verified `ks_session` cookie (CSRF enforced on unsafe methods)
    """

    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = authentication.get_authorization_header(request).decode("utf-8").strip()

        if auth_header:
            parts = auth_header.split()
            if len(parts) != 2 or parts[0].lower() != self.keyword.lower():
                raise exceptions.AuthenticationFailed("Invalid Authorization header format.")

            id_token = parts[1]
            try:
                decoded = verify_id_token(id_token, check_revoked=True)
            except FirebaseAuthError as exc:
                raise exceptions.AuthenticationFailed(str(exc)) from exc
            except FirebaseServiceError as exc:
                raise exceptions.AuthenticationFailed(
                    "Authentication service unavailable."
                ) from exc

            uid = decoded.get("uid") or decoded.get("sub")
            if not uid:
                raise exceptions.AuthenticationFailed("Token is missing UID claim.")

            user = load_authenticated_user(uid, auth_method="bearer_id_token")
            if user is None:
                raise exceptions.AuthenticationFailed("User account record not found.")
            if user.account_status != "active":
                raise exceptions.AuthenticationFailed("User account is not active.")
            return (user, decoded)

        # Fallback to verified HTTP-only Firebase Session Cookie attached by middleware.
        cookie_user = getattr(request._request, "firebase_user", None)
        if cookie_user is not None:
            if request.method not in ("GET", "HEAD", "OPTIONS", "TRACE"):
                _enforce_csrf(request._request)
            return (cookie_user, None)

        return None

    def authenticate_header(self, request) -> str:
        return self.keyword

"""Middleware that verifies HTTP-only Firebase Session Cookies without SQL sessions."""

from __future__ import annotations

from django.conf import settings

from services.firebase.auth_client import verify_session_cookie
from services.firebase.exceptions import FirebaseServiceError

from .constants import SESSION_COOKIE_NAME
from .services import load_authenticated_user


class FirebaseSessionMiddleware:
    """Attach `request.firebase_user` when a valid, unrevoked `ks_session` cookie is present."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.firebase_user = None
        clear_stale_cookie = False

        session_cookie = request.COOKIES.get(SESSION_COOKIE_NAME)
        if session_cookie:
            try:
                decoded = verify_session_cookie(session_cookie, check_revoked=True)
                uid = decoded.get("uid") or decoded.get("sub")
                if uid:
                    user = load_authenticated_user(uid, auth_method="session_cookie")
                    if user and user.account_status == "active":
                        request.firebase_user = user
                    else:
                        clear_stale_cookie = True
                else:
                    clear_stale_cookie = True
            except FirebaseServiceError:
                # Expired, revoked, or invalid cookie -> clear it cleanly.
                clear_stale_cookie = True

        response = self.get_response(request)

        if clear_stale_cookie and SESSION_COOKIE_NAME not in getattr(response, "cookies", {}):
            response.delete_cookie(
                SESSION_COOKIE_NAME,
                path="/",
                samesite="Lax",
            )
            # In production HTTPS, Secure flag matches cookie creation.
            if not settings.DEBUG:
                pass
        return response

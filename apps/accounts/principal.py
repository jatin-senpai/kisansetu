"""In-memory authenticated user principal (zero Django ORM)."""

from __future__ import annotations

from dataclasses import dataclass

from .constants import ROLE_DASHBOARD_URLS, ROLE_DISPLAY_NAMES, STATE_NAMES


@dataclass(frozen=True)
class AuthenticatedUser:
    """Represents a Firebase-verified user for the duration of a single HTTP request."""

    uid: str
    email: str
    role: str
    account_status: str
    verification_status: str
    full_name: str
    display_name: str
    state_code: str
    district_name: str
    username: str = ""
    phone_number: str = ""
    preferred_language: str = "en"
    org_id: str | None = None
    auth_method: str = "session_cookie"

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def role_label(self) -> str:
        return ROLE_DISPLAY_NAMES.get(self.role, self.role.title())

    @property
    def state_name(self) -> str:
        return STATE_NAMES.get(self.state_code, self.state_code)

    @property
    def dashboard_url_name(self) -> str:
        return ROLE_DASHBOARD_URLS.get(self.role, "core:landing")

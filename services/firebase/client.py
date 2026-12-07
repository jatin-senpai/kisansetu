"""
Secure Firebase Admin SDK initialization and RTDB health checks.

Credentials are loaded strictly from environment configuration:
- FIREBASE_DATABASE_URL
- FIREBASE_CREDENTIALS_JSON (raw JSON string) OR FIREBASE_CREDENTIALS_PATH (file path)
Never expose service-account keys or private fields in responses or templates.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import firebase_admin
from django.conf import settings
from firebase_admin import credentials, db

from .exceptions import FirebaseConnectionError, FirebaseNotConfiguredError

_INIT_LOCK = threading.Lock()


def _resolve_credentials_source() -> tuple[str, Any]:
    """Return ('json', dict) or ('path', Path) if configured; otherwise raise."""
    raw_json = getattr(settings, "FIREBASE_CREDENTIALS_JSON", "") or ""
    cred_path_str = getattr(settings, "FIREBASE_CREDENTIALS_PATH", "") or ""

    if raw_json.strip():
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise FirebaseNotConfiguredError(
                "FIREBASE_CREDENTIALS_JSON is not valid JSON."
            ) from exc
        if not isinstance(parsed, dict) or "private_key" not in parsed:
            raise FirebaseNotConfiguredError(
                "FIREBASE_CREDENTIALS_JSON is missing required service-account fields."
            )
        return ("json", parsed)

    if cred_path_str.strip():
        cred_path = Path(cred_path_str)
        if not cred_path.is_absolute():
            cred_path = Path(settings.BASE_DIR) / cred_path
        if not cred_path.is_file():
            raise FirebaseNotConfiguredError(
                f"Firebase service-account file was not found at '{cred_path}'."
            )
        return ("path", str(cred_path))

    raise FirebaseNotConfiguredError(
        "Firebase Admin credentials are not configured. Set FIREBASE_CREDENTIALS_PATH or FIREBASE_CREDENTIALS_JSON."
    )


def is_firebase_configured() -> bool:
    """Return True if database URL and service-account credentials appear configured."""
    db_url = (getattr(settings, "FIREBASE_DATABASE_URL", "") or "").strip()
    if not db_url.startswith("https://"):
        return False
    try:
        _resolve_credentials_source()
        return True
    except FirebaseNotConfiguredError:
        return False


def get_firebase_app() -> firebase_admin.App:
    """Return the initialized default Firebase Admin App, initializing it once if needed."""
    db_url = (getattr(settings, "FIREBASE_DATABASE_URL", "") or "").strip()
    if not db_url:
        raise FirebaseNotConfiguredError(
            "FIREBASE_DATABASE_URL is not configured in environment settings."
        )
    if not db_url.startswith("https://"):
        raise FirebaseNotConfiguredError(
            "FIREBASE_DATABASE_URL must be a valid https:// Firebase RTDB URL."
        )

    with _INIT_LOCK:
        try:
            return firebase_admin.get_app()
        except ValueError:
            kind, source = _resolve_credentials_source()
            try:
                cred = credentials.Certificate(source)
                return firebase_admin.initialize_app(cred, {"databaseURL": db_url})
            except Exception as exc:  # noqa: BLE001 - wrap SDK init failure safely
                raise FirebaseConnectionError(
                    f"Failed to initialize Firebase Admin SDK ({kind}): {exc}"
                ) from exc


def verify_rtdb_connection() -> bool:
    """Perform a lightweight shallow read against RTDB to verify live connectivity."""
    app = get_firebase_app()
    try:
        # Shallow read on /crops avoids downloading large datasets.
        db.reference("/crops", app=app).get(shallow=True)
        return True
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(f"RTDB connection check failed: {exc}") from exc


def get_firebase_status(check_live: bool = False) -> dict[str, Any]:
    """Return non-sensitive Firebase configuration and connection diagnostics."""
    db_url = (getattr(settings, "FIREBASE_DATABASE_URL", "") or "").strip()
    web_api_key = (getattr(settings, "FIREBASE_WEB_API_KEY", "") or "").strip()
    configured = is_firebase_configured()

    status: dict[str, Any] = {
        "configured": configured,
        "databaseUrlConfigured": bool(db_url.startswith("https://")),
        "webApiKeyConfigured": bool(web_api_key),
        "connected": False,
        "error": None,
    }
    if not configured:
        status["error"] = "Firebase credentials or database URL are not configured."
        return status

    if check_live:
        try:
            status["connected"] = verify_rtdb_connection()
        except FirebaseConnectionError as exc:
            status["error"] = str(exc)
    return status


def reset_firebase_app_for_tests() -> None:
    """Delete active Firebase Admin apps during isolated unit tests."""
    with _INIT_LOCK:
        for app_name in list(firebase_admin._apps.keys()):
            firebase_admin.delete_app(firebase_admin.get_app(app_name))

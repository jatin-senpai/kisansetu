"""
Reusable Firebase Realtime Database (RTDB) CRUD, query, and transaction helpers.

Every database read/write across the Modular Monolith goes through these functions
so error handling, UTC timestamps, and atomic multi-path updates stay consistent.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from firebase_admin import db

from .client import get_firebase_app
from .exceptions import FirebaseConflictError, FirebaseConnectionError


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format (YYYY-MM-DDTHH:MM:SSZ)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_year_month(iso_timestamp: str | None = None) -> str:
    """Return YYYY-MM partition key from an ISO UTC timestamp or current UTC time."""
    if iso_timestamp and len(iso_timestamp) >= 7:
        return iso_timestamp[:7]
    return datetime.now(timezone.utc).strftime("%Y-%m")


def generate_id(prefix: str) -> str:
    """Generate a collision-resistant prefixed identifier (e.g., org_a1b2c3d4e5f6)."""
    clean_prefix = prefix.strip("_")
    return f"{clean_prefix}_{uuid.uuid4().hex[:12]}"


def _normalize_path(path: str) -> str:
    cleaned = "/" + path.lstrip("/")
    return cleaned if cleaned != "/" else "/"


def get_reference(path: str) -> db.Reference:
    """Return an authenticated RTDB Reference for the given path."""
    app = get_firebase_app()
    return db.reference(_normalize_path(path), app=app)


def read_node(path: str, shallow: bool = False) -> Any:
    """Read a JSON value from RTDB at `path` (returns None if missing)."""
    ref = get_reference(path)
    try:
        return ref.get(shallow=shallow)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(f"Failed to read RTDB path '{path}': {exc}") from exc


def write_node(path: str, data: Any) -> None:
    """Overwrite a single RTDB node at `path` using set()."""
    ref = get_reference(path)
    try:
        ref.set(data)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(f"Failed to write RTDB path '{path}': {exc}") from exc


def update_paths(updates: dict[str, Any]) -> None:
    """
    Atomically update multiple RTDB paths from root in a single fan-out write.

    Keys in `updates` should be relative to root without a leading slash
    (e.g., "users/uid_001": {...}, "publicProfiles/uid_001": {...}).
    """
    if not updates:
        return
    normalized = {key.lstrip("/"): value for key, value in updates.items()}
    root_ref = get_reference("/")
    try:
        root_ref.update(normalized)
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(f"Atomic multi-path RTDB update failed: {exc}") from exc


def delete_node(path: str) -> None:
    """Delete a node at `path` in RTDB."""
    ref = get_reference(path)
    try:
        ref.delete()
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(f"Failed to delete RTDB path '{path}': {exc}") from exc


def query_by_child(
    path: str,
    child_key: str,
    equal_to: Any = None,
    start_at: Any = None,
    end_at: Any = None,
    limit_to_first: int | None = None,
) -> dict[str, Any]:
    """Query an RTDB node ordered by `child_key` using `.indexOn` rules."""
    ref = get_reference(path)
    try:
        query = ref.order_by_child(child_key)
        if equal_to is not None:
            query = query.equal_to(equal_to)
        if start_at is not None:
            query = query.start_at(start_at)
        if end_at is not None:
            query = query.end_at(end_at)
        if limit_to_first is not None:
            query = query.limit_to_first(limit_to_first)
        result = query.get()
        return dict(result) if isinstance(result, dict) else {}
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(
            f"Failed to query RTDB path '{path}' by '{child_key}': {exc}"
        ) from exc


def run_transaction(path: str, update_fn: Callable[[Any], Any]) -> Any:
    """Execute an optimistic Compare-And-Swap transaction on `path`."""
    ref = get_reference(path)
    try:
        return ref.transaction(update_fn)
    except db.TransactionAbortedError as exc:
        raise FirebaseConflictError(f"RTDB transaction aborted at '{path}': {exc}") from exc
    except Exception as exc:  # noqa: BLE001
        raise FirebaseConnectionError(f"RTDB transaction failed at '{path}': {exc}") from exc

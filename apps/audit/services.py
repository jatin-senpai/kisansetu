"""RTDB services for reading Admin-only Audit Events (/auditEvents/{yearMonth}/{eventId})."""

from __future__ import annotations

import re
from typing import Any

from django.core.exceptions import PermissionDenied

from services.firebase.exceptions import FirebaseValidationError
from services.firebase.rtdb import read_node, utc_year_month

YEAR_MONTH_REGEX = re.compile(r"^\d{4}-\d{2}$")

OUTCOME_BADGE_META: dict[str, tuple[str, str]] = {
    "success": ("Success", "success"),
    "denied": ("Denied", "warning"),
    "error": ("Error", "danger"),
}


def assert_audit_admin(user) -> None:
    if not getattr(user, "is_authenticated", False) or getattr(user, "role", None) != "admin":
        raise PermissionDenied("Only platform administrators may inspect audit logs.")


def list_audit_months() -> list[str]:
    """Return available YYYY-MM partition keys under /auditEvents using shallow reads."""
    raw = read_node("/auditEvents", shallow=True) or {}
    months = [
        k for k in raw.keys() if isinstance(k, str) and YEAR_MONTH_REGEX.match(k)
    ] if isinstance(raw, dict) else []
    current = utc_year_month()
    if current not in months:
        months.append(current)
    months.sort(reverse=True)
    return months


def decorate_audit_event(doc: dict[str, Any]) -> dict[str, Any]:
    item = dict(doc)
    outcome = doc.get("outcome", "success")
    label, color = OUTCOME_BADGE_META.get(outcome, (outcome.title(), "secondary"))
    item["outcomeLabel"] = label
    item["outcomeColor"] = color
    return item


def query_audit_events(
    user,
    *,
    year_month: str | None = None,
    actor_role: str = "",
    action_query: str = "",
    outcome: str = "",
    search_query: str = "",
) -> dict[str, Any]:
    """Load and filter monthly audit events for administrators only."""
    assert_audit_admin(user)

    available_months = list_audit_months()
    selected_month = (year_month or "").strip() or (available_months[0] if available_months else utc_year_month())
    if not YEAR_MONTH_REGEX.match(selected_month):
        raise FirebaseValidationError("yearMonth must use YYYY-MM format (for example 2026-12).")

    raw_month = read_node(f"/auditEvents/{selected_month}") or {}
    all_events: list[dict[str, Any]] = []
    if isinstance(raw_month, dict):
        for eid, doc in raw_month.items():
            if isinstance(doc, dict):
                merged = dict(doc)
                merged.setdefault("eventId", eid)
                all_events.append(decorate_audit_event(merged))

    all_events.sort(key=lambda x: x.get("createdAt", ""), reverse=True)

    role_filter = actor_role.strip().lower()
    action_filter = action_query.strip().lower()
    outcome_filter = outcome.strip().lower()
    text_filter = search_query.strip().lower()

    filtered: list[dict[str, Any]] = []
    for ev in all_events:
        if role_filter and (ev.get("actorRole") or "").lower() != role_filter:
            continue
        if outcome_filter and (ev.get("outcome") or "").lower() != outcome_filter:
            continue
        if action_filter and action_filter not in (ev.get("action") or "").lower():
            continue
        if text_filter:
            haystack = " ".join(
                str(ev.get(k) or "")
                for k in ("eventId", "actorUid", "action", "targetEntity", "targetId", "summary")
            ).lower()
            if text_filter not in haystack:
                continue
        filtered.append(ev)

    return {
        "events": filtered,
        "selectedMonth": selected_month,
        "availableMonths": available_months,
        "totalInMonth": len(all_events),
        "filteredCount": len(filtered),
    }

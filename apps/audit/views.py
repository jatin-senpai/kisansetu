"""Web views for Admin-only Platform Audit Logs."""

from __future__ import annotations

from django.shortcuts import render

from apps.accounts.constants import VALID_ROLES
from apps.accounts.permissions import role_required
from services.firebase.exceptions import FirebaseServiceError

from .services import query_audit_events


@role_required("admin")
def admin_audit_logs_view(request):
    year_month = request.GET.get("yearMonth", "").strip()
    actor_role = request.GET.get("actorRole", "").strip()
    action_query = request.GET.get("action", "").strip()
    outcome = request.GET.get("outcome", "").strip()
    search_query = request.GET.get("q", "").strip()

    bundle = {
        "events": [],
        "selectedMonth": year_month or "",
        "availableMonths": [],
        "totalInMonth": 0,
        "filteredCount": 0,
    }
    firebase_error = None
    try:
        bundle = query_audit_events(
            request.firebase_user,
            year_month=year_month or None,
            actor_role=actor_role,
            action_query=action_query,
            outcome=outcome,
            search_query=search_query,
        )
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "audit/admin_audit_logs.html",
        {
            "page_title": "Platform Audit Logs — KisanSetu",
            "filters": {
                "yearMonth": bundle["selectedMonth"],
                "actorRole": actor_role,
                "action": action_query,
                "outcome": outcome,
                "q": search_query,
            },
            "role_choices": VALID_ROLES,
            "firebase_error": firebase_error,
            **bundle,
        },
    )

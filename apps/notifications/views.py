"""Web template views for user-scoped In-App Notifications."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import firebase_login_required
from services.firebase.exceptions import FirebaseServiceError

from .services import (
    list_notifications_for_user,
    mark_all_notifications_read,
    mark_notification_read,
)


@firebase_login_required
def notification_inbox_view(request):
    filter_mode = request.GET.get("filter", "all")
    unread_only = filter_mode == "unread"
    bundle = {"notifications": [], "unreadCount": 0, "totalCount": 0}
    firebase_error = None
    try:
        bundle = list_notifications_for_user(request.firebase_user, unread_only=unread_only)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "notifications/inbox.html",
        {
            "page_title": "Notifications — KisanSetu",
            "filter_mode": filter_mode,
            "firebase_error": firebase_error,
            **bundle,
        },
    )


@firebase_login_required
@require_POST
def mark_notification_read_view(request, notification_id: str):
    try:
        updated = mark_notification_read(request.firebase_user, notification_id)
        if request.POST.get("follow") == "1" and updated.get("targetUrl"):
            return redirect(updated["targetUrl"])
        messages.success(request, "Notification marked as read.")
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
    return redirect("notifications:inbox")


@firebase_login_required
@require_POST
def mark_all_notifications_read_view(request):
    try:
        count = mark_all_notifications_read(request.firebase_user)
        messages.success(request, f"Marked {count} notification(s) as read.")
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
    return redirect("notifications:inbox")

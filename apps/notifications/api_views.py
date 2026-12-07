"""DRF API endpoints for In-App Notifications."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFirebaseAuthenticated
from services.firebase.exceptions import (
    FirebaseNotConfiguredError,
    FirebaseServiceError,
    FirebaseValidationError,
)

from .services import (
    list_notifications_for_user,
    mark_all_notifications_read,
    mark_notification_read,
)


def _ntf_error_response(exc: Exception) -> Response:
    if isinstance(exc, FirebaseValidationError):
        if "not found" in str(exc).lower():
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class NotificationListAPIView(APIView):
    """GET /api/notifications/ — List notifications for the authenticated user."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        unread_only = request.query_params.get("unread") in ("1", "true", "yes")
        try:
            bundle = list_notifications_for_user(request.user, unread_only=unread_only)
        except FirebaseServiceError as exc:
            return _ntf_error_response(exc)
        return Response(
            {
                "results": bundle["notifications"],
                "unreadCount": bundle["unreadCount"],
                "totalCount": bundle["totalCount"],
            },
            status=status.HTTP_200_OK,
        )


class NotificationMarkReadAPIView(APIView):
    """POST /api/notifications/<notification_id>/read/ — Mark one notification as read."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, notification_id: str):
        try:
            updated = mark_notification_read(request.user, notification_id)
        except FirebaseServiceError as exc:
            return _ntf_error_response(exc)
        return Response({"notification": updated}, status=status.HTTP_200_OK)


class NotificationMarkAllReadAPIView(APIView):
    """POST /api/notifications/read-all/ — Mark all notifications for the user as read."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request):
        try:
            marked_count = mark_all_notifications_read(request.user)
        except FirebaseServiceError as exc:
            return _ntf_error_response(exc)
        return Response({"markedCount": marked_count}, status=status.HTTP_200_OK)

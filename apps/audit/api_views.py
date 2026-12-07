"""DRF API endpoints for Admin-only Platform Audit Logs."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFirebaseAuthenticated, IsPlatformAdmin
from services.firebase.exceptions import (
    FirebaseNotConfiguredError,
    FirebaseServiceError,
    FirebaseValidationError,
)

from .services import query_audit_events


def _audit_error_response(exc: Exception) -> Response:
    if isinstance(exc, PermissionDenied):
        return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, FirebaseValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class AdminAuditLogListAPIView(APIView):
    """GET /api/audit/events/ — Query /auditEvents/{yearMonth} (Admin only)."""

    permission_classes = [IsFirebaseAuthenticated, IsPlatformAdmin]

    def get(self, request):
        try:
            bundle = query_audit_events(
                request.user,
                year_month=request.query_params.get("yearMonth"),
                actor_role=request.query_params.get("actorRole", ""),
                action_query=request.query_params.get("action", ""),
                outcome=request.query_params.get("outcome", ""),
                search_query=request.query_params.get("q", ""),
            )
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _audit_error_response(exc)
        return Response(
            {
                "results": bundle["events"],
                "selectedMonth": bundle["selectedMonth"],
                "availableMonths": bundle["availableMonths"],
                "totalInMonth": bundle["totalInMonth"],
                "count": bundle["filteredCount"],
            },
            status=status.HTTP_200_OK,
        )

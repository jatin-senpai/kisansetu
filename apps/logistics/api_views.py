"""DRF API endpoints for Transport Jobs, Transporter assignment, and Delivery tracking."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFirebaseAuthenticated
from services.firebase.exceptions import (
    FirebaseConflictError,
    FirebaseNotConfiguredError,
    FirebaseServiceError,
    FirebaseValidationError,
)

from .serializers import AssignTransportJobSerializer, UpdateTransportStatusSerializer
from .services import (
    assign_transport_job,
    get_transport_job_detail,
    list_active_transporters,
    list_transport_jobs_for_user,
    update_transport_job_status,
)


def _logistics_error_response(exc: Exception) -> Response:
    if isinstance(exc, PermissionDenied):
        return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, FirebaseConflictError):
        return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
    if isinstance(exc, FirebaseValidationError):
        if "not found" in str(exc).lower():
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class ActiveTransportersAPIView(APIView):
    """GET /api/logistics/transporters/ — List active transporter accounts for assignment."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        if request.user.role not in ("farmer", "buyer", "fpo_operator", "admin"):
            return Response(
                {"detail": "Your role cannot list transporters for assignment."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            transporters = list_active_transporters()
        except FirebaseServiceError as exc:
            return _logistics_error_response(exc)
        return Response(
            {"results": transporters, "count": len(transporters)},
            status=status.HTTP_200_OK,
        )


class TransportJobListAPIView(APIView):
    """GET /api/logistics/jobs/ — List transport jobs scoped to the signed-in transporter (or admin)."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        try:
            jobs = list_transport_jobs_for_user(request.user)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _logistics_error_response(exc)
        return Response({"results": jobs, "count": len(jobs)}, status=status.HTTP_200_OK)


class AssignTransportJobAPIView(APIView):
    """POST /api/logistics/orders/<order_id>/assign/ — Assign a transporter to a confirmed order."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, order_id: str):
        serializer = AssignTransportJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            job = assign_transport_job(request.user, order_id, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _logistics_error_response(exc)
        return Response({"job": job}, status=status.HTTP_201_CREATED)


class TransportJobDetailAPIView(APIView):
    """GET /api/logistics/jobs/<job_id>/ — Inspect a single transport job if authorized."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request, job_id: str):
        try:
            bundle = get_transport_job_detail(request.user, job_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _logistics_error_response(exc)
        if bundle is None:
            return Response({"detail": "Transport job not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)


class UpdateTransportStatusAPIView(APIView):
    """POST /api/logistics/jobs/<job_id>/status/ — Advance pickup/delivery status."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, job_id: str):
        serializer = UpdateTransportStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            job = update_transport_job_status(request.user, job_id, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _logistics_error_response(exc)
        return Response({"job": job}, status=status.HTTP_200_OK)

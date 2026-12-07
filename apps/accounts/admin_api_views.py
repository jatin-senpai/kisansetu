"""Admin-only DRF API endpoints for User Management, Verifications, Moderation, and Disputes."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from services.firebase.exceptions import FirebaseServiceError, FirebaseValidationError

from .admin_services import (
    list_all_users,
    list_verification_records,
    moderate_listing,
    review_verification_record,
    update_order_dispute_status,
    update_user_account_status,
)
from .permissions import IsPlatformAdmin


def _admin_err(exc: FirebaseServiceError) -> Response:
    if isinstance(exc, FirebaseValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


class AdminUsersAPIView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        try:
            users = list_all_users(
                role_filter=request.query_params.get("role", "").strip(),
                status_filter=request.query_params.get("status", "").strip(),
            )
        except FirebaseServiceError as exc:
            return _admin_err(exc)
        return Response({"results": users, "count": len(users)}, status=status.HTTP_200_OK)


class AdminUserStatusAPIView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, uid: str):
        try:
            user_doc = update_user_account_status(
                request.user, uid, request.data.get("accountStatus", "")
            )
        except FirebaseServiceError as exc:
            return _admin_err(exc)
        return Response({"user": user_doc}, status=status.HTTP_200_OK)


class AdminVerificationsAPIView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        try:
            records = list_verification_records(
                status_filter=request.query_params.get("status", "").strip()
            )
        except FirebaseServiceError as exc:
            return _admin_err(exc)
        return Response({"results": records, "count": len(records)}, status=status.HTTP_200_OK)


class AdminReviewVerificationAPIView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, verification_id: str):
        try:
            rec = review_verification_record(
                request.user,
                verification_id,
                request.data.get("decision", ""),
                request.data.get("rejectionReason", ""),
            )
        except FirebaseServiceError as exc:
            return _admin_err(exc)
        return Response({"verification": rec}, status=status.HTTP_200_OK)


class AdminModerateListingAPIView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, listing_id: str):
        try:
            listing = moderate_listing(
                request.user,
                listing_id,
                request.data.get("newStatus", ""),
                request.data.get("reason", ""),
            )
        except FirebaseServiceError as exc:
            return _admin_err(exc)
        return Response({"listing": listing}, status=status.HTTP_200_OK)


class AdminOrderDisputeAPIView(APIView):
    permission_classes = [IsPlatformAdmin]

    def post(self, request, order_id: str):
        try:
            order = update_order_dispute_status(
                request.user,
                order_id,
                request.data.get("targetStatus", ""),
                request.data.get("reason", ""),
            )
        except FirebaseServiceError as exc:
            return _admin_err(exc)
        return Response({"order": order}, status=status.HTTP_200_OK)

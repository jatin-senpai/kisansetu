"""DRF API endpoints for Offer Acceptance, Orders, and Off-Platform Payment Tracking."""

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

from .serializers import AcceptOfferSerializer, DeclarePaymentSerializer, OrderReasonSerializer
from .services import (
    accept_offer_and_create_order,
    cancel_order,
    complete_order,
    declare_off_platform_payment,
    get_order_detail_bundle,
    list_orders_for_user,
    settle_payment_record,
)


def _order_error_response(exc: Exception) -> Response:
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


class OfferAcceptAPIView(APIView):
    """POST /api/offers/<offer_id>/accept/ — Atomically reserve listing quantity and create Order."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, offer_id: str):
        serializer = AcceptOfferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order_doc, created_new = accept_offer_and_create_order(
                request.user, offer_id, serializer.validated_data
            )
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        return Response(
            {"order": order_doc, "idempotentReplay": not created_new},
            status=status.HTTP_201_CREATED if created_new else status.HTTP_200_OK,
        )


class OrderListAPIView(APIView):
    """GET /api/orders/ — List orders scoped by role via secondary RTDB indexes."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        try:
            orders = list_orders_for_user(request.user)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        return Response({"results": orders, "count": len(orders)}, status=status.HTTP_200_OK)


class OrderDetailAPIView(APIView):
    """GET /api/orders/<order_id>/ — Return order, immutable snapshot, events, and payments."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request, order_id: str):
        try:
            bundle = get_order_detail_bundle(request.user, order_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        if bundle is None:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)


class OrderCancelAPIView(APIView):
    """POST /api/orders/<order_id>/cancel/."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, order_id: str):
        serializer = OrderReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order_doc = cancel_order(
                request.user, order_id, serializer.validated_data.get("reason", "")
            )
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        return Response({"order": order_doc}, status=status.HTTP_200_OK)


class OrderCompleteAPIView(APIView):
    """POST /api/orders/<order_id>/complete/."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, order_id: str):
        serializer = OrderReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order_doc = complete_order(
                request.user, order_id, serializer.validated_data.get("reason", "")
            )
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        return Response({"order": order_doc}, status=status.HTTP_200_OK)


class OrderDeclarePaymentAPIView(APIView):
    """POST /api/orders/<order_id>/payments/ — Buyer declares off-platform payment."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, order_id: str):
        serializer = DeclarePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payment_doc, created_new = declare_off_platform_payment(
                request.user, order_id, serializer.validated_data
            )
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        return Response(
            {"payment": payment_doc, "idempotentReplay": not created_new},
            status=status.HTTP_201_CREATED if created_new else status.HTTP_200_OK,
        )


class OrderSettlePaymentAPIView(APIView):
    """POST /api/orders/<order_id>/payments/<payment_id>/settle/."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, order_id: str, payment_id: str):
        try:
            payment_doc = settle_payment_record(request.user, order_id, payment_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _order_error_response(exc)
        return Response({"payment": payment_doc}, status=status.HTTP_200_OK)

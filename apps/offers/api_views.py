"""DRF API endpoints for Offers, Counteroffers, Rejections, Withdrawals, and Comparison."""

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

from .serializers import CounterOfferSerializer, CreateOfferSerializer, OfferActionNoteSerializer
from .services import (
    compare_offers_for_listing,
    counter_offer,
    create_offer,
    decorate_offer,
    get_offer_with_versions,
    list_offers_for_user,
    reject_offer,
    withdraw_offer,
)


def _offer_error_response(exc: Exception) -> Response:
    if isinstance(exc, PermissionDenied):
        return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, FirebaseConflictError):
        return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
    if isinstance(exc, FirebaseValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class OfferListCreateAPIView(APIView):
    """GET /api/offers/ & POST /api/offers/."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        try:
            offers = list_offers_for_user(request.user)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _offer_error_response(exc)
        return Response({"results": offers, "count": len(offers)}, status=status.HTTP_200_OK)

    def post(self, request):
        if request.user.role != "buyer":
            return Response(
                {"detail": "Only buyers can submit offers."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = CreateOfferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            offer_doc, created_new = create_offer(request.user, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _offer_error_response(exc)

        http_code = status.HTTP_201_CREATED if created_new else status.HTTP_200_OK
        return Response(
            {"offer": decorate_offer(offer_doc), "idempotentReplay": not created_new},
            status=http_code,
        )


class OfferDetailAPIView(APIView):
    """GET /api/offers/<offer_id>/ — Returns offer + immutable offerVersions."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request, offer_id: str):
        try:
            bundle = get_offer_with_versions(request.user, offer_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _offer_error_response(exc)
        if bundle is None:
            return Response({"detail": "Offer not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)


class OfferCounterAPIView(APIView):
    """POST /api/offers/<offer_id>/counter/."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, offer_id: str):
        serializer = CounterOfferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = counter_offer(request.user, offer_id, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            if isinstance(exc, FirebaseValidationError) and "not found" in str(exc).lower():
                return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
            return _offer_error_response(exc)
        return Response({"offer": updated}, status=status.HTTP_200_OK)


class OfferRejectAPIView(APIView):
    """POST /api/offers/<offer_id>/reject/."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, offer_id: str):
        serializer = OfferActionNoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = reject_offer(request.user, offer_id, serializer.validated_data.get("notes", ""))
        except (PermissionDenied, FirebaseServiceError) as exc:
            if isinstance(exc, FirebaseValidationError) and "not found" in str(exc).lower():
                return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
            return _offer_error_response(exc)
        return Response({"offer": updated}, status=status.HTTP_200_OK)


class OfferWithdrawAPIView(APIView):
    """POST /api/offers/<offer_id>/withdraw/."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request, offer_id: str):
        serializer = OfferActionNoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = withdraw_offer(request.user, offer_id, serializer.validated_data.get("notes", ""))
        except (PermissionDenied, FirebaseServiceError) as exc:
            if isinstance(exc, FirebaseValidationError) and "not found" in str(exc).lower():
                return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
            return _offer_error_response(exc)
        return Response({"offer": updated}, status=status.HTTP_200_OK)


class ListingOfferCompareAPIView(APIView):
    """GET /api/offers/compare/<listing_id>/ — Side-by-side offer comparison for owner/FPO."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request, listing_id: str):
        try:
            bundle = compare_offers_for_listing(request.user, listing_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _offer_error_response(exc)
        if bundle is None:
            return Response({"detail": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)

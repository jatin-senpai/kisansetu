"""DRF API endpoints for Produce Listing Management & Status Transitions."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasAllowedRole, IsFirebaseAuthenticated
from services.firebase.exceptions import (
    FirebaseNotConfiguredError,
    FirebaseServiceError,
    FirebaseValidationError,
)

from .serializers import CreateListingSerializer, EditListingSerializer
from .services import (
    create_listing,
    edit_listing,
    get_listing_for_user,
    list_listings_for_user,
    transition_listing_status,
)


def _listing_error_response(exc: Exception) -> Response:
    if isinstance(exc, PermissionDenied):
        return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, FirebaseValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class ListingListCreateAPIView(APIView):
    """GET /api/listings/ & POST /api/listings/."""

    allowed_roles = ("farmer", "fpo_operator", "admin")
    permission_classes = [IsFirebaseAuthenticated, HasAllowedRole]

    def get(self, request):
        try:
            listings = list_listings_for_user(request.user)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _listing_error_response(exc)
        return Response({"results": listings, "count": len(listings)}, status=status.HTTP_200_OK)

    def post(self, request):
        if request.user.role not in ("farmer", "fpo_operator"):
            return Response(
                {"detail": "Only farmers or authorised FPO operators can create listings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = CreateListingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            listing = create_listing(request.user, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _listing_error_response(exc)
        return Response({"listing": listing}, status=status.HTTP_201_CREATED)


class ListingDetailAPIView(APIView):
    """GET/PUT/PATCH /api/listings/<listing_id>/."""

    allowed_roles = ("farmer", "fpo_operator", "admin")
    permission_classes = [IsFirebaseAuthenticated, HasAllowedRole]

    def get(self, request, listing_id: str):
        try:
            listing = get_listing_for_user(request.user, listing_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _listing_error_response(exc)
        if listing is None:
            return Response({"detail": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"listing": listing}, status=status.HTTP_200_OK)

    def put(self, request, listing_id: str):
        serializer = EditListingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            listing = edit_listing(request.user, listing_id, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            if isinstance(exc, FirebaseValidationError) and "not found" in str(exc).lower():
                return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
            return _listing_error_response(exc)
        return Response({"listing": listing}, status=status.HTTP_200_OK)

    def patch(self, request, listing_id: str):
        existing = None
        try:
            existing = get_listing_for_user(request.user, listing_id)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _listing_error_response(exc)
        if existing is None:
            return Response({"detail": "Listing not found."}, status=status.HTTP_404_NOT_FOUND)

        merged = {
            "cropId": existing["cropId"],
            "varietyId": existing["varietyId"],
            "gradeId": existing["gradeId"],
            "unitId": existing["unitId"],
            "farmId": existing.get("farmId"),
            "title": existing["title"],
            "description": existing.get("description", ""),
            "totalQuantity": existing["totalQuantity"],
            "askingPricePerUnitPaise": existing["askingPricePerUnitPaise"],
            "minAcceptablePricePerUnitPaise": existing.get("minAcceptablePricePerUnitPaise"),
            "stateCode": existing["stateCode"],
            "districtName": existing["districtName"],
            "pickupLocationSummary": existing["pickupLocationSummary"],
            "nearestMandiId": existing.get("nearestMandiId"),
            "harvestDate": existing["harvestDate"],
            "expiresAt": existing["expiresAt"],
        }
        for key, value in request.data.items():
            merged[key] = value
        serializer = EditListingSerializer(
            data=merged,
            context={"raw_keys": set(request.data.keys())},
        )
        serializer.is_valid(raise_exception=True)
        try:
            listing = edit_listing(request.user, listing_id, serializer.validated_data)
        except (PermissionDenied, FirebaseServiceError) as exc:
            return _listing_error_response(exc)
        return Response({"listing": listing}, status=status.HTTP_200_OK)


class _ListingStatusTransitionAPIView(APIView):
    allowed_roles = ("farmer", "fpo_operator", "admin")
    permission_classes = [IsFirebaseAuthenticated, HasAllowedRole]
    action_name = ""

    def post(self, request, listing_id: str):
        try:
            listing = transition_listing_status(request.user, listing_id, self.action_name)
        except (PermissionDenied, FirebaseServiceError) as exc:
            if isinstance(exc, FirebaseValidationError) and "not found" in str(exc).lower():
                return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)
            return _listing_error_response(exc)
        return Response({"listing": listing}, status=status.HTTP_200_OK)


class ListingPauseAPIView(_ListingStatusTransitionAPIView):
    action_name = "pause"


class ListingActivateAPIView(_ListingStatusTransitionAPIView):
    action_name = "activate"


class ListingCloseAPIView(_ListingStatusTransitionAPIView):
    action_name = "close"

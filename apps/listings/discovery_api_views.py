"""DRF API endpoints for Buyer Discovery & Sanitized Listing Inspection."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsFirebaseAuthenticated
from services.firebase.exceptions import FirebaseNotConfiguredError, FirebaseServiceError

from .discovery_serializers import ListingDiscoveryFilterSerializer
from .discovery_services import get_discoverable_listing_detail, search_discoverable_listings


class MarketplaceListingSearchAPIView(APIView):
    """GET /api/marketplace/listings/ — Authenticated discovery across active listings."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        serializer = ListingDiscoveryFilterSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        try:
            results = search_discoverable_listings(serializer.validated_data)
        except FirebaseNotConfiguredError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)


class MarketplaceListingDetailAPIView(APIView):
    """GET /api/marketplace/listings/<listing_id>/ — Sanitized buyer-safe listing details."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request, listing_id: str):
        try:
            listing = get_discoverable_listing_detail(listing_id)
        except FirebaseNotConfiguredError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        if listing is None:
            return Response(
                {"detail": "Listing not found or no longer available."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({"listing": listing}, status=status.HTTP_200_OK)

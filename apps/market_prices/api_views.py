"""DRF API endpoints for Mandis, Price Sources, and Observed Mandi Prices."""

from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsPlatformAdmin
from services.firebase.exceptions import (
    FirebaseNotConfiguredError,
    FirebaseServiceError,
    FirebaseValidationError,
)

from .serializers import MandiSerializer, MarketPriceSerializer, PriceSourceSerializer
from .services import (
    list_mandis,
    list_price_sources,
    query_market_prices,
    record_market_price,
    upsert_mandi,
    upsert_price_source,
)


def _price_err(exc: FirebaseServiceError) -> Response:
    if isinstance(exc, FirebaseValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class MandiListCreateAPIView(APIView):
    """GET /api/mandis/ (public) & POST /api/mandis/ (admin only)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsPlatformAdmin()]

    def get(self, request):
        state_code = request.query_params.get("stateCode", "").strip()
        try:
            mandis = list_mandis(state_code=state_code)
        except FirebaseServiceError as exc:
            return _price_err(exc)
        return Response({"results": mandis, "count": len(mandis)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = MandiSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            mandi = upsert_mandi(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _price_err(exc)
        return Response({"mandi": mandi}, status=status.HTTP_201_CREATED)


class PriceSourceListCreateAPIView(APIView):
    """GET /api/price-sources/ (public) & POST /api/price-sources/ (admin only)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsPlatformAdmin()]

    def get(self, request):
        try:
            sources = list_price_sources()
        except FirebaseServiceError as exc:
            return _price_err(exc)
        return Response({"results": sources, "count": len(sources)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = PriceSourceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            src = upsert_price_source(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _price_err(exc)
        return Response({"priceSource": src}, status=status.HTTP_201_CREATED)


class MarketPriceListCreateAPIView(APIView):
    """GET /api/mandi-prices/ (public verified prices) & POST /api/mandi-prices/ (admin only)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsPlatformAdmin()]

    def get(self, request):
        include_unverified = (
            getattr(request.user, "role", None) == "admin"
            and request.query_params.get("include_unverified") == "true"
        )
        try:
            prices = query_market_prices(
                state_code=request.query_params.get("stateCode", "").strip(),
                crop_id=request.query_params.get("cropId", "").strip(),
                mandi_id=request.query_params.get("mandiId", "").strip(),
                from_date=request.query_params.get("fromDate", "").strip(),
                to_date=request.query_params.get("toDate", "").strip(),
                include_unverified=include_unverified,
            )
        except FirebaseServiceError as exc:
            return _price_err(exc)
        return Response({"results": prices, "count": len(prices)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = MarketPriceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            price_doc = record_market_price(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _price_err(exc)
        return Response({"marketPrice": price_doc}, status=status.HTTP_201_CREATED)

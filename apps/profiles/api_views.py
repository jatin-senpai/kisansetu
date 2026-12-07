"""DRF API endpoints for Farmer, Buyer, and Transporter profiles with strict ownership checks."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import (
    IsBuyer,
    IsFarmer,
    IsOwnerOrAdmin,
    IsTransporter,
    ensure_owner_or_admin,
)
from services.firebase.exceptions import FirebaseServiceError

from .serializers import (
    BuyerProfileSerializer,
    FarmerProfileSerializer,
    TransporterProfileSerializer,
)
from .services import (
    get_buyer_profile_bundle,
    get_farmer_profile_bundle,
    get_transporter_profile_bundle,
    upsert_buyer_profile,
    upsert_farmer_profile,
    upsert_transporter_profile,
)


class FarmerProfileAPIView(APIView):
    """GET/PUT /api/profiles/farmer/<uid>/ — Private farmer profile restricted to owner or admin."""

    allowed_roles = ("farmer", "admin")
    permission_classes = [IsOwnerOrAdmin]

    def _check_access(self, request, uid: str):
        if request.user.role not in self.allowed_roles:
            raise PermissionDenied("Farmer role or admin privilege is required.")
        ensure_owner_or_admin(request.user, uid)

    def get(self, request, uid: str):
        self._check_access(request, uid)
        try:
            bundle = get_farmer_profile_bundle(uid)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if not bundle["user"]:
            return Response({"detail": "Farmer account not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)

    def put(self, request, uid: str):
        self._check_access(request, uid)
        serializer = FarmerProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            bundle = upsert_farmer_profile(uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(bundle, status=status.HTTP_200_OK)


class BuyerProfileAPIView(APIView):
    """GET/PUT /api/profiles/buyer/<uid>/ — Private buyer profile restricted to owner or admin."""

    allowed_roles = ("buyer", "admin")
    permission_classes = [IsOwnerOrAdmin]

    def _check_access(self, request, uid: str):
        if request.user.role not in self.allowed_roles:
            raise PermissionDenied("Buyer role or admin privilege is required.")
        ensure_owner_or_admin(request.user, uid)

    def get(self, request, uid: str):
        self._check_access(request, uid)
        try:
            bundle = get_buyer_profile_bundle(uid)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if not bundle["user"]:
            return Response({"detail": "Buyer account not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)

    def put(self, request, uid: str):
        self._check_access(request, uid)
        serializer = BuyerProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            bundle = upsert_buyer_profile(uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(bundle, status=status.HTTP_200_OK)


class TransporterProfileAPIView(APIView):
    """GET/PUT /api/profiles/transporter/<uid>/ — Transporter profile restricted to owner or admin."""

    allowed_roles = ("transporter", "admin")
    permission_classes = [IsOwnerOrAdmin]

    def _check_access(self, request, uid: str):
        if request.user.role not in self.allowed_roles:
            raise PermissionDenied("Transporter role or admin privilege is required.")
        ensure_owner_or_admin(request.user, uid)

    def get(self, request, uid: str):
        self._check_access(request, uid)
        try:
            bundle = get_transporter_profile_bundle(uid)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if not bundle["user"]:
            return Response({"detail": "Transporter account not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)

    def put(self, request, uid: str):
        self._check_access(request, uid)
        serializer = TransporterProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            bundle = upsert_transporter_profile(uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(bundle, status=status.HTTP_200_OK)

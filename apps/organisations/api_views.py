"""DRF API endpoints for FPO organisation profiles with strict ownership checks."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOwnerOrAdmin, ensure_owner_or_admin
from services.firebase.exceptions import FirebaseServiceError

from .serializers import FPOOrganisationSerializer
from .services import get_fpo_bundle_for_operator, upsert_fpo_organisation


class FPOOrganisationAPIView(APIView):
    """GET/PUT /api/organisations/fpo/<uid>/ — Restricted to the FPO operator or admin."""

    allowed_roles = ("fpo_operator", "admin")
    permission_classes = [IsOwnerOrAdmin]

    def _check_access(self, request, uid: str):
        if request.user.role not in self.allowed_roles:
            raise PermissionDenied("FPO Operator role or admin privilege is required.")
        ensure_owner_or_admin(request.user, uid)

    def get(self, request, uid: str):
        self._check_access(request, uid)
        try:
            bundle = get_fpo_bundle_for_operator(uid)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if not bundle["user"]:
            return Response({"detail": "FPO Operator account not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(bundle, status=status.HTTP_200_OK)

    def put(self, request, uid: str):
        self._check_access(request, uid)
        serializer = FPOOrganisationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            bundle = upsert_fpo_organisation(uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(bundle, status=status.HTTP_200_OK)

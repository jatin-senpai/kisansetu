"""DRF API endpoints for Crop Catalogue, Varieties, Units, and Quality Grades."""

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

from .serializers import (
    CropSerializer,
    CropVarietySerializer,
    QualityGradeSerializer,
    UnitSerializer,
)
from .services import (
    get_crop,
    list_crops,
    list_quality_grades,
    list_units,
    list_varieties_for_crop,
    upsert_crop,
    upsert_quality_grade,
    upsert_unit,
    upsert_variety,
)


def _firebase_error_response(exc: FirebaseServiceError) -> Response:
    if isinstance(exc, FirebaseValidationError):
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, FirebaseNotConfiguredError):
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


class CropListCreateAPIView(APIView):
    """GET /api/crops/ (public) & POST /api/crops/ (admin only)."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get(self, request):
        search = request.query_params.get("search", "")
        category = request.query_params.get("category", "")
        include_inactive = (
            getattr(request.user, "role", None) == "admin"
            and request.query_params.get("include_inactive") == "true"
        )
        try:
            crops = list_crops(search=search, category=category, include_inactive=include_inactive)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"results": crops, "count": len(crops)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = CropSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            crop = upsert_crop(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"crop": crop}, status=status.HTTP_201_CREATED)


class CropDetailAPIView(APIView):
    """GET /api/crops/<crop_id>/ (public) & PUT/PATCH (admin only)."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get(self, request, crop_id: str):
        try:
            crop = get_crop(crop_id)
            if not crop:
                return Response({"detail": "Crop not found."}, status=status.HTTP_404_NOT_FOUND)
            varieties = list_varieties_for_crop(crop_id)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"crop": crop, "varieties": varieties}, status=status.HTTP_200_OK)

    def put(self, request, crop_id: str):
        serializer = CropSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            crop = upsert_crop(request.user.uid, request.user.role, serializer.validated_data, crop_id=crop_id)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"crop": crop}, status=status.HTTP_200_OK)

    def patch(self, request, crop_id: str):
        return self.put(request, crop_id)


class CropVarietiesAPIView(APIView):
    """GET /api/crops/<crop_id>/varieties/ (public) & POST (admin only)."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get(self, request, crop_id: str):
        try:
            crop = get_crop(crop_id)
            if not crop:
                return Response({"detail": "Crop not found."}, status=status.HTTP_404_NOT_FOUND)
            varieties = list_varieties_for_crop(crop_id)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"cropId": crop_id, "results": varieties, "count": len(varieties)}, status=status.HTTP_200_OK)

    def post(self, request, crop_id: str):
        payload = dict(request.data)
        payload["cropId"] = crop_id
        serializer = CropVarietySerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        try:
            variety = upsert_variety(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"variety": variety}, status=status.HTTP_201_CREATED)


class UnitListCreateAPIView(APIView):
    """GET /api/units/ (public) & POST /api/units/ (admin only)."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get(self, request):
        try:
            units = list_units()
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"results": units, "count": len(units)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = UnitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            unit = upsert_unit(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"unit": unit}, status=status.HTTP_201_CREATED)


class QualityGradeListCreateAPIView(APIView):
    """GET /api/quality-grades/ (public) & POST /api/quality-grades/ (admin only)."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsPlatformAdmin()]

    def get(self, request):
        try:
            grades = list_quality_grades()
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"results": grades, "count": len(grades)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = QualityGradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            grade = upsert_quality_grade(request.user.uid, request.user.role, serializer.validated_data)
        except FirebaseServiceError as exc:
            return _firebase_error_response(exc)
        return Response({"qualityGrade": grade}, status=status.HTTP_201_CREATED)

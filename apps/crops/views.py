"""Public Crop Catalogue views and Admin Catalogue Management views."""

from __future__ import annotations

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from services.firebase.exceptions import FirebaseNotConfiguredError, FirebaseServiceError

from .constants import CROP_CATEGORIES, CROP_SEASONS, GRADE_CODES, UNIT_CODES
from .serializers import (
    CropSerializer,
    CropVarietySerializer,
    QualityGradeSerializer,
    UnitSerializer,
)
from .services import (
    get_crop,
    list_all_varieties,
    list_crops,
    list_quality_grades,
    list_units,
    list_varieties_for_crop,
    seed_demo_catalogue,
    upsert_crop,
    upsert_quality_grade,
    upsert_unit,
    upsert_variety,
)


def public_crop_catalogue_view(request):
    """Display searchable public crop catalogue backed by Firebase RTDB."""
    search = request.GET.get("search", "").strip()
    category = request.GET.get("category", "").strip()
    firebase_error = None
    crops = []
    units = []
    grades = []

    try:
        crops = list_crops(search=search, category=category)
        units = list_units()
        grades = list_quality_grades()
    except FirebaseNotConfiguredError as exc:
        firebase_error = str(exc)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "crops/catalogue_list.html",
        {
            "page_title": "Crop Catalogue — KisanSetu",
            "crops": crops,
            "units": units,
            "grades": grades,
            "categories": CROP_CATEGORIES,
            "search": search,
            "selected_category": category,
            "firebase_error": firebase_error,
        },
    )


def public_crop_detail_view(request, crop_id: str):
    """Display crop details (English/Hindi/Punjabi names), varieties, units, and grades."""
    try:
        crop = get_crop(crop_id)
        if not crop:
            raise Http404("Crop not found.")
        varieties = list_varieties_for_crop(crop_id)
        units = list_units()
        grades = list_quality_grades()
    except FirebaseServiceError as exc:
        messages.warning(request, str(exc))
        return redirect("crops:catalogue_list")

    return render(
        request,
        "crops/crop_detail.html",
        {
            "page_title": f"{crop['cropName']} — Crop Catalogue",
            "crop": crop,
            "varieties": varieties,
            "units": units,
            "grades": grades,
        },
    )


@role_required("admin")
def admin_catalogue_view(request):
    """Admin-controlled crop, variety, unit, and quality grade management."""
    user = request.firebase_user
    firebase_error = None

    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "add_crop":
                ser = CropSerializer(
                    data={
                        "cropId": request.POST.get("cropId", "").strip() or None,
                        "cropCode": request.POST.get("cropCode", ""),
                        "cropName": request.POST.get("cropName", ""),
                        "localNameHi": request.POST.get("localNameHi", ""),
                        "localNamePa": request.POST.get("localNamePa", ""),
                        "category": request.POST.get("category", "grain"),
                        "defaultUnitId": request.POST.get("defaultUnitId", ""),
                        "agmarknetCommodityName": request.POST.get("agmarknetCommodityName", ""),
                        "isActive": request.POST.get("isActive", "on") == "on",
                    }
                )
                if ser.is_valid():
                    upsert_crop(user.uid, user.role, ser.validated_data)
                    messages.success(request, "Crop saved to RTDB catalogue.")
                    return redirect("crops:admin_catalogue")
                for msg in _flatten_serializer_errors(ser.errors):
                    messages.error(request, msg)

            elif action == "add_variety":
                ser = CropVarietySerializer(
                    data={
                        "cropId": request.POST.get("cropId", ""),
                        "varietyCode": request.POST.get("varietyCode", ""),
                        "varietyName": request.POST.get("varietyName", ""),
                        "typicalSeason": request.POST.get("typicalSeason", "rabi"),
                        "agmarknetVarietyName": request.POST.get("agmarknetVarietyName", ""),
                        "isActive": True,
                    }
                )
                if ser.is_valid():
                    upsert_variety(user.uid, user.role, ser.validated_data)
                    messages.success(request, "Crop variety saved to RTDB catalogue.")
                    return redirect("crops:admin_catalogue")
                for msg in _flatten_serializer_errors(ser.errors):
                    messages.error(request, msg)

            elif action == "add_unit":
                ser = UnitSerializer(
                    data={
                        "unitCode": request.POST.get("unitCode", ""),
                        "unitName": request.POST.get("unitName", ""),
                        "conversionToKg": request.POST.get("conversionToKg", 1),
                        "isActive": True,
                    }
                )
                if ser.is_valid():
                    upsert_unit(user.uid, user.role, ser.validated_data)
                    messages.success(request, "Measurement unit saved to RTDB catalogue.")
                    return redirect("crops:admin_catalogue")
                for msg in _flatten_serializer_errors(ser.errors):
                    messages.error(request, msg)

            elif action == "add_grade":
                ser = QualityGradeSerializer(
                    data={
                        "gradeCode": request.POST.get("gradeCode", ""),
                        "gradeName": request.POST.get("gradeName", ""),
                        "description": request.POST.get("description", ""),
                        "maxMoisturePercent": request.POST.get("maxMoisturePercent") or None,
                        "maxForeignMatterPercent": request.POST.get("maxForeignMatterPercent") or None,
                        "isActive": True,
                    }
                )
                if ser.is_valid():
                    upsert_quality_grade(user.uid, user.role, ser.validated_data)
                    messages.success(request, "Quality grade saved to RTDB catalogue.")
                    return redirect("crops:admin_catalogue")
                for msg in _flatten_serializer_errors(ser.errors):
                    messages.error(request, msg)
        except FirebaseServiceError as exc:
            messages.error(request, str(exc))

    crops = []
    varieties = []
    units = []
    grades = []
    try:
        crops = list_crops(include_inactive=True)
        varieties = list_all_varieties(include_inactive=True)
        units = list_units(include_inactive=True)
        grades = list_quality_grades(include_inactive=True)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "crops/admin_catalogue.html",
        {
            "page_title": "Admin Crop Catalogue — KisanSetu",
            "crops": crops,
            "varieties": varieties,
            "units": units,
            "grades": grades,
            "categories": CROP_CATEGORIES,
            "seasons": CROP_SEASONS,
            "unit_codes": UNIT_CODES,
            "grade_codes": GRADE_CODES,
            "firebase_error": firebase_error,
        },
    )


@role_required("admin")
@require_POST
def admin_seed_catalogue_view(request):
    """Idempotently seed starter demo crop catalogue into Firebase RTDB."""
    user = request.firebase_user
    try:
        counts = seed_demo_catalogue(actor_uid=user.uid, actor_role=user.role)
        total = sum(counts.values())
        if total == 0:
            messages.info(request, "Starter demo catalogue is already seeded (no duplicates added).")
        else:
            messages.success(
                request,
                f"Seeded starter demo catalogue: {counts['crops']} crops, {counts['cropVarieties']} varieties, {counts['units']} units, {counts['qualityGrades']} grades.",
            )
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
    return redirect("crops:admin_catalogue")

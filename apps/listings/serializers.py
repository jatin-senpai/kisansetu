"""DRF serializers validating Farm creation, Listing creation/editing, and FPO membership."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from rest_framework import serializers

from apps.accounts.serializers import validate_state_district

from .state_machine import INITIAL_CREATE_STATUSES

IRRIGATION_TYPES = ("canal", "tubewell", "canal_and_tubewell", "rainfed", "drip")
SOIL_TYPES = ("alluvial", "loamy", "sandy_loam", "clay_loam", "other")

PROTECTED_LISTING_FIELDS = {
    "listingId",
    "farmerUid",
    "orgId",
    "availableQuantity",
    "reservedQuantity",
    "activeOfferCount",
    "listingStatus",
    "cropStatusKey",
    "districtStatusKey",
    "createdAt",
    "schemaVersion",
}


def rupees_to_paise(raw_rupees: str) -> int:
    """Convert a decimal INR string (e.g. '2450.50') to exact integer paise without float math."""
    cleaned = str(raw_rupees).strip()
    if not cleaned:
        raise ValueError("Price is required.")
    try:
        dec = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("Enter a valid numeric price in INR.") from exc
    if dec < 0:
        raise ValueError("Price must be non-negative.")
    scaled = dec * Decimal("100")
    if scaled != scaled.to_integral_value():
        raise ValueError("Price supports at most 2 decimal places (paise precision).")
    return int(scaled)


class StrictIntegerField(serializers.IntegerField):
    """IntegerField that rejects floats and booleans (e.g. 2450.5 or True)."""

    def to_internal_value(self, data):
        if isinstance(data, bool) or isinstance(data, float):
            raise serializers.ValidationError("Must be an exact integer value.")
        if isinstance(data, str) and "." in data.strip():
            raise serializers.ValidationError("Must be a whole integer without decimals.")
        return super().to_internal_value(data)


class FarmCreateSerializer(serializers.Serializer):
    farmName = serializers.CharField(min_length=2, max_length=100)
    stateCode = serializers.ChoiceField(choices=("PB", "HR"))
    districtName = serializers.CharField(min_length=2, max_length=60)
    tehsilOrBlock = serializers.CharField(min_length=2, max_length=60)
    villageName = serializers.CharField(min_length=2, max_length=80)
    areaInAcres = StrictIntegerField(min_value=1, max_value=10000)
    irrigationType = serializers.ChoiceField(choices=IRRIGATION_TYPES, default="canal_and_tubewell")
    soilType = serializers.ChoiceField(choices=SOIL_TYPES, default="alluvial")

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        return attrs


class _BaseListingInputSerializer(serializers.Serializer):
    cropId = serializers.CharField(min_length=3, max_length=40)
    varietyId = serializers.CharField(min_length=3, max_length=40)
    gradeId = serializers.CharField(min_length=3, max_length=40)
    unitId = serializers.CharField(min_length=3, max_length=40)
    farmId = serializers.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)
    title = serializers.CharField(min_length=5, max_length=140)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    totalQuantity = StrictIntegerField(min_value=1, max_value=1000000)
    askingPricePerUnitPaise = StrictIntegerField(min_value=0, max_value=1000000000)
    minAcceptablePricePerUnitPaise = StrictIntegerField(
        min_value=0, max_value=1000000000, required=False, allow_null=True
    )
    stateCode = serializers.ChoiceField(choices=("PB", "HR"))
    districtName = serializers.CharField(min_length=2, max_length=60)
    pickupLocationSummary = serializers.CharField(min_length=5, max_length=150)
    nearestMandiId = serializers.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)
    harvestDate = serializers.DateField(input_formats=["%Y-%m-%d"])
    expiresAt = serializers.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)

    def validate_title(self, value: str) -> str:
        return " ".join(value.strip().split())

    def validate_pickupLocationSummary(self, value: str) -> str:
        return " ".join(value.strip().split())

    def validate_harvestDate(self, value: date) -> date:
        if value > datetime.now(timezone.utc).date():
            raise serializers.ValidationError("Harvest/availability date cannot be in the future.")
        return value

    def validate_expiresAt(self, value: str | None) -> str | None:
        if not value:
            return None
        cleaned = value.strip()
        try:
            parsed = datetime.strptime(cleaned, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise serializers.ValidationError(
                "expiresAt must use UTC ISO format YYYY-MM-DDTHH:MM:SSZ."
            ) from exc
        if parsed <= datetime.now(timezone.utc):
            raise serializers.ValidationError("expiresAt must be in the future.")
        return cleaned

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        min_price = attrs.get("minAcceptablePricePerUnitPaise")
        asking = attrs["askingPricePerUnitPaise"]
        if min_price is not None and min_price > asking:
            raise serializers.ValidationError(
                {"minAcceptablePricePerUnitPaise": "Minimum acceptable price cannot exceed asking price."}
            )
        attrs["farmId"] = (attrs.get("farmId") or "").strip() or None
        attrs["nearestMandiId"] = (attrs.get("nearestMandiId") or "").strip() or None
        attrs["description"] = (attrs.get("description") or "").strip()
        return attrs


class CreateListingSerializer(_BaseListingInputSerializer):
    """Validates POST /api/listings/ payloads."""

    farmerUid = serializers.CharField(max_length=128, required=False, allow_blank=True)
    listingStatus = serializers.ChoiceField(choices=INITIAL_CREATE_STATUSES, default="active")


class EditListingSerializer(_BaseListingInputSerializer):
    """Validates PUT/PATCH /api/listings/<id>/ while rejecting protected system/ownership fields."""

    def validate(self, attrs):
        raw_keys = self.context.get("raw_keys") or set(getattr(self, "initial_data", {}).keys())
        tampered = sorted(field for field in PROTECTED_LISTING_FIELDS if field in raw_keys)
        if tampered:
            raise serializers.ValidationError(
                {
                    "detail": f"Protected fields cannot be modified directly: {', '.join(tampered)}. Use dedicated status endpoints for status transitions."
                }
            )
        return super().validate(attrs)


class AddFPOMemberSerializer(serializers.Serializer):
    """Validates adding/authorising a farmer member into an FPO organisation."""

    farmerIdentifier = serializers.CharField(min_length=3, max_length=150)
    memberRole = serializers.ChoiceField(choices=("member", "aggregator"), default="member")

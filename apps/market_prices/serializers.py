"""DRF serializers validating Mandis, Price Sources, and Market Price entries."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

from rest_framework import serializers

from apps.accounts.serializers import validate_state_district
from apps.listings.serializers import StrictIntegerField

from .constants import (
    PRICE_VERIFICATION_STATUSES,
    RELIABILITY_TIERS,
    SOURCE_CODES,
    SOURCE_TYPES,
)

ID_REGEX = re.compile(r"^[a-z0-9_]{3,50}$")


class MandiSerializer(serializers.Serializer):
    mandiId = serializers.CharField(min_length=3, max_length=50, required=False)
    marketName = serializers.CharField(min_length=3, max_length=120)
    agmarknetMarketCode = serializers.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)
    stateCode = serializers.ChoiceField(choices=("PB", "HR"))
    districtName = serializers.CharField(min_length=2, max_length=60)
    isActive = serializers.BooleanField(default=True)

    def validate_mandiId(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not ID_REGEX.match(cleaned):
            raise serializers.ValidationError("mandiId must use lowercase letters, numbers, or underscores.")
        return cleaned

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        return attrs


class PriceSourceSerializer(serializers.Serializer):
    priceSourceId = serializers.CharField(min_length=3, max_length=50, required=False)
    sourceCode = serializers.ChoiceField(choices=SOURCE_CODES)
    sourceName = serializers.CharField(min_length=3, max_length=120)
    sourceType = serializers.ChoiceField(choices=SOURCE_TYPES)
    authorityName = serializers.CharField(min_length=3, max_length=150)
    reliabilityTier = serializers.ChoiceField(choices=RELIABILITY_TIERS)
    isActive = serializers.BooleanField(default=True)


class MarketPriceSerializer(serializers.Serializer):
    """Validate observed mandi prices strictly in integer paise with source & date."""

    mandiId = serializers.CharField(min_length=3, max_length=50)
    cropId = serializers.CharField(min_length=3, max_length=40)
    varietyId = serializers.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)
    unitId = serializers.CharField(min_length=3, max_length=40)
    priceSourceId = serializers.CharField(min_length=3, max_length=50)
    minPricePaise = StrictIntegerField(min_value=1, max_value=1000000000)
    maxPricePaise = StrictIntegerField(min_value=1, max_value=1000000000)
    modalPricePaise = StrictIntegerField(min_value=1, max_value=1000000000)
    observedDate = serializers.DateField(input_formats=["%Y-%m-%d"])
    verificationStatus = serializers.ChoiceField(
        choices=PRICE_VERIFICATION_STATUSES,
        default="verified",
        required=False,
    )
    notes = serializers.CharField(max_length=300, required=False, allow_blank=True, allow_null=True)

    def validate_observedDate(self, value: date) -> date:
        if value > datetime.now(timezone.utc).date():
            raise serializers.ValidationError("Observed mandi price date cannot be in the future.")
        return value

    def validate(self, attrs):
        min_p = attrs["minPricePaise"]
        max_p = attrs["maxPricePaise"]
        modal_p = attrs["modalPricePaise"]
        if max_p < min_p:
            raise serializers.ValidationError({"maxPricePaise": "Max price must be >= min price."})
        if modal_p < min_p or modal_p > max_p:
            raise serializers.ValidationError(
                {"modalPricePaise": "Modal price must lie between minPricePaise and maxPricePaise."}
            )
        attrs["varietyId"] = (attrs.get("varietyId") or "").strip() or None
        attrs["notes"] = (attrs.get("notes") or "").strip() or None
        return attrs

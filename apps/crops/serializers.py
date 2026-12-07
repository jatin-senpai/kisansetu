"""DRF serializers validating Crop, Variety, Unit, and Quality Grade records."""

from __future__ import annotations

import re

from rest_framework import serializers

from .constants import CROP_CATEGORIES, CROP_SEASONS, GRADE_CODES, UNIT_CODES

CROP_CODE_REGEX = re.compile(r"^[A-Z0-9_]{2,20}$")
ID_SLUG_REGEX = re.compile(r"^[a-z0-9_]{3,40}$")


class UnitSerializer(serializers.Serializer):
    unitId = serializers.CharField(min_length=3, max_length=40, required=False)
    unitCode = serializers.ChoiceField(choices=UNIT_CODES)
    unitName = serializers.CharField(min_length=2, max_length=40)
    baseUnitCode = serializers.ChoiceField(choices=("KG",), default="KG")
    conversionToKg = serializers.IntegerField(min_value=1, max_value=100000)
    isActive = serializers.BooleanField(default=True)

    def validate_unitId(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not ID_SLUG_REGEX.match(cleaned):
            raise serializers.ValidationError("unitId must use lowercase letters, numbers, or underscores.")
        return cleaned


class QualityGradeSerializer(serializers.Serializer):
    gradeId = serializers.CharField(min_length=3, max_length=40, required=False)
    gradeCode = serializers.ChoiceField(choices=GRADE_CODES)
    gradeName = serializers.CharField(min_length=2, max_length=60)
    description = serializers.CharField(min_length=5, max_length=300)
    maxMoisturePercent = serializers.IntegerField(min_value=0, max_value=100, required=False, allow_null=True)
    maxForeignMatterPercent = serializers.IntegerField(min_value=0, max_value=100, required=False, allow_null=True)
    isActive = serializers.BooleanField(default=True)

    def validate_gradeId(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not ID_SLUG_REGEX.match(cleaned):
            raise serializers.ValidationError("gradeId must use lowercase letters, numbers, or underscores.")
        return cleaned


class CropSerializer(serializers.Serializer):
    cropId = serializers.CharField(min_length=3, max_length=40, required=False)
    cropCode = serializers.CharField(min_length=2, max_length=20)
    cropName = serializers.CharField(min_length=2, max_length=80)
    localNameHi = serializers.CharField(max_length=80, required=False, allow_blank=True)
    localNamePa = serializers.CharField(max_length=80, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=CROP_CATEGORIES)
    defaultUnitId = serializers.CharField(min_length=3, max_length=40)
    agmarknetCommodityName = serializers.CharField(max_length=80, required=False, allow_blank=True, allow_null=True)
    isActive = serializers.BooleanField(default=True)

    def validate_cropId(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not ID_SLUG_REGEX.match(cleaned):
            raise serializers.ValidationError("cropId must use lowercase letters, numbers, or underscores.")
        return cleaned

    def validate_cropCode(self, value: str) -> str:
        cleaned = value.strip().upper()
        if not CROP_CODE_REGEX.match(cleaned):
            raise serializers.ValidationError("cropCode must be 2–20 uppercase letters, digits, or underscores.")
        return cleaned


class CropVarietySerializer(serializers.Serializer):
    varietyId = serializers.CharField(min_length=3, max_length=40, required=False)
    cropId = serializers.CharField(min_length=3, max_length=40)
    varietyCode = serializers.CharField(min_length=2, max_length=30)
    varietyName = serializers.CharField(min_length=2, max_length=100)
    typicalSeason = serializers.ChoiceField(choices=CROP_SEASONS)
    agmarknetVarietyName = serializers.CharField(max_length=80, required=False, allow_blank=True, allow_null=True)
    isActive = serializers.BooleanField(default=True)

    def validate_varietyId(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not ID_SLUG_REGEX.match(cleaned):
            raise serializers.ValidationError("varietyId must use lowercase letters, numbers, or underscores.")
        return cleaned

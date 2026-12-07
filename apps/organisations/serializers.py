"""DRF serializer validating `/organisations/{orgId}` against data-dictionary.md."""

from __future__ import annotations

import re

from rest_framework import serializers

from apps.accounts.serializers import PHONE_REGEX, validate_state_district

ORG_TYPES = ("fpo", "cooperative", "mandi_committee")
MASKED_PHONE_REGEX = re.compile(r"^\+91[6-9]\d{4}\*{4}\d$")


def _mask_phone(value: str) -> str:
    cleaned = value.strip().replace(" ", "")
    if MASKED_PHONE_REGEX.match(cleaned):
        return cleaned
    if PHONE_REGEX.match(cleaned):
        return f"{cleaned[:8]}****{cleaned[-1]}"
    raise serializers.ValidationError(
        "Contact phone must be a valid +91XXXXXXXXXX or masked +91XXXXX****X format."
    )


class FPOOrganisationSerializer(serializers.Serializer):
    """Validates FPO organisation creation and editing fields."""

    orgName = serializers.CharField(min_length=3, max_length=150)
    orgType = serializers.ChoiceField(choices=ORG_TYPES, default="fpo")
    registrationNumber = serializers.CharField(min_length=5, max_length=60)
    stateCode = serializers.ChoiceField(choices=("PB", "HR"))
    districtName = serializers.CharField(min_length=2, max_length=60)
    blockName = serializers.CharField(min_length=2, max_length=60, required=False, allow_blank=True)
    contactPhoneMasked = serializers.CharField(max_length=20)
    memberCount = serializers.IntegerField(min_value=0, max_value=100000)

    def validate_orgName(self, value: str) -> str:
        return " ".join(value.strip().split())

    def validate_registrationNumber(self, value: str) -> str:
        return value.strip().upper()

    def validate_contactPhoneMasked(self, value: str) -> str:
        return _mask_phone(value)

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        attrs["blockName"] = attrs.get("blockName", "").strip()
        return attrs

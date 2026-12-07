"""DRF serializers validating Farmer, Buyer, and Transporter profile writes against RTDB schema."""

from __future__ import annotations

import re

from rest_framework import serializers

from apps.accounts.constants import VALID_LANGUAGES
from apps.accounts.serializers import PHONE_REGEX, validate_state_district

BUYER_TYPES = ("wholesaler", "miller", "retailer", "exporter", "processor", "fpo_buyer")
RAW_SENSITIVE_DIGITS_REGEX = re.compile(r"\b\d{10,16}\b")
MANDI_LICENSE_REGEX = re.compile(r"^[A-Za-z0-9\-/]{4,40}$")


def _mask_payout_display(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return ""
    if "@" in cleaned:
        local, domain = cleaned.split("@", 1)
        visible = local[:4] if len(local) > 4 else local[:1]
        return f"UPI: {visible}****@{domain}" if not cleaned.startswith("UPI:") else cleaned
    if RAW_SENSITIVE_DIGITS_REGEX.search(cleaned.replace(" ", "")):
        digits = re.sub(r"\D", "", cleaned)
        return f"A/C: XXXX-{digits[-4:]}"
    return cleaned[:80]


def _normalize_bool_map(raw_value, allowed_keys: set[str] | None = None) -> dict[str, bool]:
    """Convert a list of IDs or comma-separated string or dict into `{id: True}` RTDB map."""
    if not raw_value:
        return {}
    if isinstance(raw_value, dict):
        items = [str(k).strip() for k, v in raw_value.items() if v]
    elif isinstance(raw_value, (list, tuple, set)):
        items = [str(x).strip() for x in raw_value if str(x).strip()]
    elif isinstance(raw_value, str):
        items = [x.strip() for x in raw_value.split(",") if x.strip()]
    else:
        raise serializers.ValidationError("Expected a map or list of identifiers.")

    result: dict[str, bool] = {}
    for item in items:
        if allowed_keys is not None and item not in allowed_keys:
            raise serializers.ValidationError(f"Invalid option '{item}'.")
        result[item] = True
    return result


class BaseUserIdentityFieldsMixin(serializers.Serializer):
    """Safe user identity fields editable across Farmer, Buyer, and Transporter profiles."""

    fullName = serializers.CharField(min_length=2, max_length=100)
    phoneNumber = serializers.CharField(max_length=15)
    stateCode = serializers.ChoiceField(choices=("PB", "HR"))
    districtName = serializers.CharField(min_length=2, max_length=60)
    preferredLanguage = serializers.ChoiceField(choices=VALID_LANGUAGES, default="en")

    def validate_fullName(self, value: str) -> str:
        return " ".join(value.strip().split())

    def validate_phoneNumber(self, value: str) -> str:
        cleaned = value.strip().replace(" ", "")
        if not PHONE_REGEX.match(cleaned):
            raise serializers.ValidationError("Phone number must follow +91XXXXXXXXXX format.")
        return cleaned


class FarmerProfileSerializer(BaseUserIdentityFieldsMixin):
    """Validates `/farmerProfiles/{uid}` + synced `/users/{uid}` & `/publicProfiles/{uid}` fields."""

    totalFarmsCount = serializers.IntegerField(min_value=0, max_value=100)
    totalCultivatedAcres = serializers.IntegerField(min_value=0, max_value=10000)
    payoutAccountMasked = serializers.CharField(max_length=80, required=False, allow_blank=True)
    primaryCropIds = serializers.JSONField(required=False)
    preferredMandiIds = serializers.JSONField(required=False)

    def validate_payoutAccountMasked(self, value: str) -> str:
        return _mask_payout_display(value)

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        attrs["primaryCropIds"] = _normalize_bool_map(attrs.get("primaryCropIds"))
        attrs["preferredMandiIds"] = _normalize_bool_map(attrs.get("preferredMandiIds"))
        return attrs


class BuyerProfileSerializer(BaseUserIdentityFieldsMixin):
    """Validates `/buyerProfiles/{uid}` + synced `/users/{uid}` & `/publicProfiles/{uid}` fields."""

    businessName = serializers.CharField(min_length=2, max_length=150)
    buyerType = serializers.ChoiceField(choices=BUYER_TYPES)
    gstinMasked = serializers.CharField(max_length=30, required=False, allow_blank=True)
    mandiLicenseNumber = serializers.CharField(max_length=40, required=False, allow_blank=True)
    registeredStateCode = serializers.ChoiceField(choices=("PB", "HR"))
    registeredDistrictName = serializers.CharField(min_length=2, max_length=60)
    operatingStates = serializers.JSONField(required=True)
    preferredCropIds = serializers.JSONField(required=False)

    def validate_gstinMasked(self, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            return ""
        # Mask middle characters if a full 15-char GSTIN is supplied.
        if len(cleaned) == 15 and "*" not in cleaned:
            return f"{cleaned[:7]}****{cleaned[11:]}"
        return cleaned

    def validate_mandiLicenseNumber(self, value: str) -> str:
        cleaned = value.strip()
        if cleaned and not MANDI_LICENSE_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "Mandi license number must be 4–40 alphanumeric, hyphen, or slash characters."
            )
        return cleaned

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        attrs["registeredDistrictName"] = validate_state_district(
            attrs["registeredStateCode"], attrs["registeredDistrictName"]
        )
        op_states = _normalize_bool_map(attrs.get("operatingStates"), allowed_keys={"PB", "HR"})
        if not op_states:
            raise serializers.ValidationError({"operatingStates": "Select at least one state (PB or HR)."})
        attrs["operatingStates"] = op_states
        attrs["preferredCropIds"] = _normalize_bool_map(attrs.get("preferredCropIds"))
        return attrs


class TransporterProfileSerializer(BaseUserIdentityFieldsMixin):
    """
    Validates Transporter profile using approved RTDB paths:
    `/users/{uid}`, `/publicProfiles/{uid}`, and optional `/verificationRecords` (driving_license_rc).
    """

    drivingLicenseMasked = serializers.CharField(max_length=40, required=False, allow_blank=True)

    def validate_drivingLicenseMasked(self, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            return ""
        if len(cleaned) >= 8 and "*" not in cleaned:
            return f"{cleaned[:4]}****{cleaned[-4:]}"
        return cleaned

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        return attrs

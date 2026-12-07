"""DRF serializers for assigning Transport Jobs and updating delivery status."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from rest_framework import serializers

from apps.listings.serializers import StrictIntegerField

from .state_machine import TRANSPORT_STATUSES, VEHICLE_TYPES

VEHICLE_NUM_REGEX = re.compile(r"^[A-Z]{2}[\-\s]?\d{1,2}[\-\s]?[A-Z]{1,3}[\-\s]?\d{1,4}$")


class AssignTransportJobSerializer(serializers.Serializer):
    transporterUid = serializers.CharField(min_length=3, max_length=128)
    vehicleNumber = serializers.CharField(min_length=6, max_length=20)
    vehicleType = serializers.ChoiceField(choices=VEHICLE_TYPES)
    scheduledPickupAt = serializers.CharField(min_length=16, max_length=30)
    freightFeePaise = StrictIntegerField(min_value=0, max_value=100000000)

    def validate_vehicleNumber(self, value: str) -> str:
        cleaned = value.strip().upper()
        if not VEHICLE_NUM_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "Enter a valid Indian vehicle registration number (e.g., PB-10-GH-4421)."
            )
        return cleaned

    def validate_scheduledPickupAt(self, value: str) -> str:
        cleaned = value.strip()
        try:
            datetime.strptime(cleaned, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise serializers.ValidationError(
                "scheduledPickupAt must use UTC ISO format YYYY-MM-DDTHH:MM:SSZ."
            ) from exc
        return cleaned


class UpdateTransportStatusSerializer(serializers.Serializer):
    targetStatus = serializers.ChoiceField(choices=TRANSPORT_STATUSES)
    proofOfDeliveryRef = serializers.CharField(max_length=200, required=False, allow_blank=True, allow_null=True)
    notes = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate_proofOfDeliveryRef(self, value: str | None) -> str | None:
        if not value:
            return None
        return value.strip()

    def validate_notes(self, value: str) -> str:
        return value.strip()

    def validate(self, attrs: dict) -> dict:
        if attrs.get("targetStatus") == "delivered" and not attrs.get("proofOfDeliveryRef"):
            raise serializers.ValidationError(
                {"proofOfDeliveryRef": "Proof of delivery reference is required to mark a job delivered."}
            )
        return attrs

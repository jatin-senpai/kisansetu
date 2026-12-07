"""DRF serializers validating Offer submission, counteroffers, and rejections/withdrawals."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone

from rest_framework import serializers

from apps.listings.serializers import StrictIntegerField

from .state_machine import DELIVERY_PREFERENCES

IDEMPOTENCY_KEY_REGEX = re.compile(r"^[A-Za-z0-9_\-]{8,128}$")


class CreateOfferSerializer(serializers.Serializer):
    """Validate structured buyer offer inputs against data-dictionary.md."""

    listingId = serializers.CharField(min_length=3, max_length=64)
    offeredQuantity = StrictIntegerField(min_value=1, max_value=1000000)
    offeredPricePerUnitPaise = StrictIntegerField(min_value=1, max_value=1000000000)
    deliveryPreference = serializers.ChoiceField(choices=DELIVERY_PREFERENCES)
    proposedPickupDate = serializers.DateField(input_formats=["%Y-%m-%d"])
    buyerNotes = serializers.CharField(max_length=500, required=False, allow_blank=True)
    expiresAt = serializers.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)
    idempotencyKey = serializers.CharField(min_length=8, max_length=128)

    def validate_proposedPickupDate(self, value: date) -> date:
        if value < datetime.now(timezone.utc).date():
            raise serializers.ValidationError("Proposed pickup date cannot be in the past.")
        return value

    def validate_idempotencyKey(self, value: str) -> str:
        cleaned = value.strip()
        if not IDEMPOTENCY_KEY_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "idempotencyKey must be 8–128 alphanumeric, hyphen, or underscore characters."
            )
        return cleaned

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

    def validate_buyerNotes(self, value: str) -> str:
        return value.strip()


class CounterOfferSerializer(serializers.Serializer):
    """Validate a counteroffer revision by buyer, farmer, or authorised FPO."""

    offeredQuantity = StrictIntegerField(min_value=1, max_value=1000000)
    offeredPricePerUnitPaise = StrictIntegerField(min_value=1, max_value=1000000000)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate_notes(self, value: str) -> str:
        return value.strip()


class OfferActionNoteSerializer(serializers.Serializer):
    """Optional note when rejecting or withdrawing an offer."""

    notes = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate_notes(self, value: str) -> str:
        return value.strip()

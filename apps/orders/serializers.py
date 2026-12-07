"""DRF serializers for Offer Acceptance, Order Actions, and Off-Platform Payment Declarations."""

from __future__ import annotations

import re

from rest_framework import serializers

from apps.listings.serializers import StrictIntegerField
from apps.offers.serializers import IDEMPOTENCY_KEY_REGEX

from .state_machine import PAYMENT_METHODS

TXN_REF_REGEX = re.compile(r"^[A-Za-z0-9\-/]{6,80}$")


class AcceptOfferSerializer(serializers.Serializer):
    """Validate offer acceptance request including delivery destination & idempotencyKey."""

    deliveryDestinationSummary = serializers.CharField(
        min_length=5,
        max_length=180,
        required=False,
        allow_blank=True,
    )
    idempotencyKey = serializers.CharField(min_length=8, max_length=128)

    def validate_idempotencyKey(self, value: str) -> str:
        cleaned = value.strip()
        if not IDEMPOTENCY_KEY_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "idempotencyKey must be 8–128 alphanumeric, hyphen, or underscore characters."
            )
        return cleaned


class OrderReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate_reason(self, value: str) -> str:
        return value.strip()


class DeclarePaymentSerializer(serializers.Serializer):
    """Validate buyer's off-platform payment declaration (no live gateway/escrow in MVP)."""

    paymentMethod = serializers.ChoiceField(choices=PAYMENT_METHODS)
    amountPaise = StrictIntegerField(min_value=1, max_value=10000000000)
    transactionReference = serializers.CharField(min_length=6, max_length=80)
    idempotencyKey = serializers.CharField(min_length=8, max_length=128)

    def validate_transactionReference(self, value: str) -> str:
        cleaned = value.strip()
        if not TXN_REF_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "Transaction reference must be 6–80 alphanumeric, hyphen, or slash characters."
            )
        return cleaned

    def validate_idempotencyKey(self, value: str) -> str:
        cleaned = value.strip()
        if not IDEMPOTENCY_KEY_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "idempotencyKey must be 8–128 alphanumeric, hyphen, or underscore characters."
            )
        return cleaned

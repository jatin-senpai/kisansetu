"""DRF serializers for user registration, login, and token exchange."""

from __future__ import annotations

import re

from rest_framework import serializers

from .constants import DISTRICTS_BY_STATE, PUBLIC_REGISTRATION_ROLES, VALID_LANGUAGES

USERNAME_REGEX = re.compile(r"^[a-z0-9_]{4,32}$")
PHONE_REGEX = re.compile(r"^\+91[6-9]\d{9}$")


def validate_state_district(state_code: str, district_name: str) -> str:
    """Validate that `district_name` belongs to Punjab ('PB') or Haryana ('HR')."""
    allowed = DISTRICTS_BY_STATE.get(state_code, set())
    cleaned = district_name.strip()
    # Match case-insensitively and normalize to canonical district spelling.
    for canonical in allowed:
        if canonical.lower() == cleaned.lower():
            return canonical
    raise serializers.ValidationError(
        f"'{district_name}' is not a recognized district in {'Punjab' if state_code == 'PB' else 'Haryana'}."
    )


class RegisterSerializer(serializers.Serializer):
    """Validate new user registration inputs without allowing self-assigned admin roles."""

    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(min_length=8, max_length=128, write_only=True)
    username = serializers.CharField(min_length=4, max_length=32)
    fullName = serializers.CharField(min_length=2, max_length=100)
    role = serializers.ChoiceField(choices=PUBLIC_REGISTRATION_ROLES)
    phoneNumber = serializers.CharField(max_length=15)
    stateCode = serializers.ChoiceField(choices=("PB", "HR"))
    districtName = serializers.CharField(min_length=2, max_length=60)
    preferredLanguage = serializers.ChoiceField(choices=VALID_LANGUAGES, default="en", required=False)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_username(self, value: str) -> str:
        cleaned = value.strip().lower()
        if not USERNAME_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "Username must be 4–32 characters using only lowercase letters, numbers, and underscores."
            )
        return cleaned

    def validate_fullName(self, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise serializers.ValidationError("Full name must be at least 2 characters.")
        return cleaned

    def validate_phoneNumber(self, value: str) -> str:
        cleaned = value.strip().replace(" ", "")
        if not PHONE_REGEX.match(cleaned):
            raise serializers.ValidationError(
                "Phone number must be a valid Indian mobile number in +91XXXXXXXXXX format."
            )
        return cleaned

    def validate(self, attrs):
        attrs["districtName"] = validate_state_district(attrs["stateCode"], attrs["districtName"])
        attrs.setdefault("preferredLanguage", "en")
        return attrs


class LoginSerializer(serializers.Serializer):
    """Validate email/password credentials submitted for Firebase sign-in."""

    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(min_length=1, max_length=128, write_only=True)

    def validate_email(self, value: str) -> str:
        return value.strip().lower()


class SessionExchangeSerializer(serializers.Serializer):
    """Validate a Firebase ID Token submitted by a client SDK for HTTP-only session creation."""

    idToken = serializers.CharField(min_length=20)

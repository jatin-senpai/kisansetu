"""DRF serializers validating Buyer Discovery search & filter parameters."""

from __future__ import annotations

from rest_framework import serializers

from .serializers import rupees_to_paise

SORT_OPTIONS = ("newest", "price_asc", "price_desc", "quantity_desc")


class ListingDiscoveryFilterSerializer(serializers.Serializer):
    """Validate search, crop/district/grade, quantity, price (INR or paise), and sort params."""

    q = serializers.CharField(max_length=100, required=False, allow_blank=True)
    cropId = serializers.CharField(max_length=40, required=False, allow_blank=True)
    varietyId = serializers.CharField(max_length=40, required=False, allow_blank=True)
    gradeId = serializers.CharField(max_length=40, required=False, allow_blank=True)
    stateCode = serializers.ChoiceField(choices=("", "PB", "HR"), required=False, allow_blank=True)
    districtName = serializers.CharField(max_length=60, required=False, allow_blank=True)
    minQuantity = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    maxQuantity = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    minPriceInr = serializers.CharField(max_length=20, required=False, allow_blank=True)
    maxPriceInr = serializers.CharField(max_length=20, required=False, allow_blank=True)
    minPricePaise = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    maxPricePaise = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    sort = serializers.ChoiceField(choices=SORT_OPTIONS, default="newest", required=False)

    def validate(self, attrs):
        min_paise = attrs.get("minPricePaise")
        max_paise = attrs.get("maxPricePaise")

        if min_paise is None and attrs.get("minPriceInr", "").strip():
            try:
                min_paise = rupees_to_paise(attrs["minPriceInr"])
            except ValueError as exc:
                raise serializers.ValidationError({"minPriceInr": str(exc)}) from exc

        if max_paise is None and attrs.get("maxPriceInr", "").strip():
            try:
                max_paise = rupees_to_paise(attrs["maxPriceInr"])
            except ValueError as exc:
                raise serializers.ValidationError({"maxPriceInr": str(exc)}) from exc

        if min_paise is not None and max_paise is not None and min_paise > max_paise:
            raise serializers.ValidationError(
                {"maxPriceInr": "Maximum price cannot be less than minimum price."}
            )

        min_qty = attrs.get("minQuantity")
        max_qty = attrs.get("maxQuantity")
        if min_qty is not None and max_qty is not None and min_qty > max_qty:
            raise serializers.ValidationError(
                {"maxQuantity": "Maximum quantity cannot be less than minimum quantity."}
            )

        attrs["minPricePaise"] = min_paise
        attrs["maxPricePaise"] = max_paise
        attrs["q"] = attrs.get("q", "").strip()
        attrs["cropId"] = attrs.get("cropId", "").strip()
        attrs["varietyId"] = attrs.get("varietyId", "").strip()
        attrs["gradeId"] = attrs.get("gradeId", "").strip()
        attrs["stateCode"] = attrs.get("stateCode", "").strip()
        attrs["districtName"] = attrs.get("districtName", "").strip()
        attrs["sort"] = attrs.get("sort") or "newest"
        return attrs

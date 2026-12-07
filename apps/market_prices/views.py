"""Public Mandi Price Discovery views and Admin Mandi Price Management views."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.constants import DISTRICTS_BY_STATE
from apps.accounts.permissions import role_required
from apps.accounts.views import _flatten_serializer_errors
from apps.core.views import DEMO_MANDI_PRICES
from apps.crops.services import list_all_varieties, list_crops, list_units
from apps.listings.serializers import rupees_to_paise
from services.firebase.client import is_firebase_configured
from services.firebase.exceptions import FirebaseServiceError
from services.market_data.agmarknet import MarketDataUnavailableError

from .constants import PRICE_VERIFICATION_STATUSES
from .serializers import MandiSerializer, MarketPriceSerializer
from .services import (
    list_mandis,
    list_price_sources,
    query_market_prices,
    record_market_price,
    seed_starter_mandis_and_sources,
    sync_agmarknet_for_state,
    update_market_price_verification,
    upsert_mandi,
)


def public_mandi_prices_view(request):
    """
    Public Mandi Prices page.
    Reads verified RTDB records when Firebase is configured, displaying freshness
    indicators and clear empty states without ever fabricating prices.
    """
    state_code = request.GET.get("stateCode", "").strip()
    crop_id = request.GET.get("cropId", "").strip()
    mandi_id = request.GET.get("mandiId", "").strip()
    from_date = request.GET.get("fromDate", "").strip()
    to_date = request.GET.get("toDate", "").strip()

    using_illustrative_fallback = False
    firebase_error = None
    prices = []
    crops = []
    mandis = []

    if is_firebase_configured():
        try:
            prices = query_market_prices(
                state_code=state_code,
                crop_id=crop_id,
                mandi_id=mandi_id,
                from_date=from_date,
                to_date=to_date,
            )
            crops = list_crops()
            mandis = list_mandis(state_code=state_code)
        except FirebaseServiceError as exc:
            firebase_error = str(exc)
    else:
        using_illustrative_fallback = True
        prices = DEMO_MANDI_PRICES

    return render(
        request,
        "market_prices/public_mandi_prices.html",
        {
            "page_title": "Mandi Prices — KisanSetu",
            "prices": prices,
            "crops": crops,
            "mandis": mandis,
            "using_illustrative_fallback": using_illustrative_fallback,
            "firebase_error": firebase_error,
            "filters": {
                "stateCode": state_code,
                "cropId": crop_id,
                "mandiId": mandi_id,
                "fromDate": from_date,
                "toDate": to_date,
            },
        },
    )


@role_required("admin")
def admin_mandi_prices_view(request):
    """Admin-only Mandi Price entry, Mandi directory, and AGMARKNET sync panel."""
    user = request.firebase_user
    firebase_error = None

    if request.method == "POST":
        action = request.POST.get("action", "")
        try:
            if action == "add_price":
                try:
                    min_p = rupees_to_paise(request.POST.get("minPriceInr", ""))
                    max_p = rupees_to_paise(request.POST.get("maxPriceInr", ""))
                    modal_p = rupees_to_paise(request.POST.get("modalPriceInr", ""))
                except ValueError as exc:
                    messages.error(request, f"Price error: {exc}")
                    return redirect("market_prices:admin_mandi_prices")

                ser = MarketPriceSerializer(
                    data={
                        "mandiId": request.POST.get("mandiId", ""),
                        "cropId": request.POST.get("cropId", ""),
                        "varietyId": request.POST.get("varietyId", ""),
                        "unitId": request.POST.get("unitId", ""),
                        "priceSourceId": request.POST.get("priceSourceId", "src_admin_manual"),
                        "minPricePaise": min_p,
                        "maxPricePaise": max_p,
                        "modalPricePaise": modal_p,
                        "observedDate": request.POST.get("observedDate", ""),
                        "verificationStatus": request.POST.get("verificationStatus", "verified"),
                        "notes": request.POST.get("notes", ""),
                    }
                )
                if ser.is_valid():
                    record_market_price(user.uid, user.role, ser.validated_data)
                    messages.success(request, "Verified mandi price saved to Firebase RTDB.")
                    return redirect("market_prices:admin_mandi_prices")
                for msg in _flatten_serializer_errors(ser.errors):
                    messages.error(request, msg)

            elif action == "add_mandi":
                ser = MandiSerializer(
                    data={
                        "marketName": request.POST.get("marketName", ""),
                        "agmarknetMarketCode": request.POST.get("agmarknetMarketCode", ""),
                        "stateCode": request.POST.get("stateCode", "PB"),
                        "districtName": request.POST.get("districtName", ""),
                        "isActive": True,
                    }
                )
                if ser.is_valid():
                    upsert_mandi(user.uid, user.role, ser.validated_data)
                    messages.success(request, "Mandi added to directory.")
                    return redirect("market_prices:admin_mandi_prices")
                for msg in _flatten_serializer_errors(ser.errors):
                    messages.error(request, msg)

            elif action == "verify_price":
                update_market_price_verification(
                    user,
                    request.POST.get("stateCode", ""),
                    request.POST.get("yearMonth", ""),
                    request.POST.get("priceId", ""),
                    request.POST.get("verificationStatus", "verified"),
                )
                messages.success(request, "Mandi price verification status updated.")
                return redirect("market_prices:admin_mandi_prices")
        except FirebaseServiceError as exc:
            messages.error(request, str(exc))

    mandis = []
    sources = []
    crops = []
    varieties = []
    units = []
    prices = []
    try:
        mandis = list_mandis(include_inactive=True)
        sources = list_price_sources(include_inactive=True)
        crops = list_crops()
        varieties = list_all_varieties()
        units = list_units()
        prices = query_market_prices(include_unverified=True)
    except FirebaseServiceError as exc:
        firebase_error = str(exc)

    return render(
        request,
        "market_prices/admin_mandi_prices.html",
        {
            "page_title": "Admin Mandi Price Management — KisanSetu",
            "mandis": mandis,
            "sources": sources,
            "crops": crops,
            "varieties": varieties,
            "units": units,
            "prices": prices,
            "verification_statuses": PRICE_VERIFICATION_STATUSES,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
            "firebase_error": firebase_error,
        },
    )


@role_required("admin")
@require_POST
def admin_seed_mandis_view(request):
    user = request.firebase_user
    try:
        counts = seed_starter_mandis_and_sources(actor_uid=user.uid, actor_role=user.role)
        messages.success(
            request,
            f"Starter mandis/sources check complete ({counts['mandis']} mandis, {counts['priceSources']} sources added).",
        )
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
    return redirect("market_prices:admin_mandi_prices")


@role_required("admin")
@require_POST
def admin_sync_agmarknet_view(request):
    state_code = request.POST.get("stateCode", "PB")
    try:
        res = sync_agmarknet_for_state(request.firebase_user, state_code)
        messages.info(
            request,
            f"Fetched {res['fetched']} authorised AGMARKNET records for {res['stateName']}.",
        )
    except MarketDataUnavailableError as exc:
        messages.warning(request, str(exc))
    except FirebaseServiceError as exc:
        messages.error(request, str(exc))
    return redirect("market_prices:admin_mandi_prices")

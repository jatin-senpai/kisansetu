"""
Authorised AGMARKNET / data.gov.in market price adapter.

Important rule:
- Never fabricate live mandi prices.
- Automated sync runs only when `AGMARKNET_API_KEY` (or an authorised feed URL)
  is configured in environment variables; otherwise raises MarketDataUnavailableError
  so admins can use verified manual fallback (`ADMIN_MANUAL`).
"""

from __future__ import annotations

import os
from typing import Any

import requests


class MarketDataUnavailableError(Exception):
    """Raised when automated AGMARKNET API credentials are missing or unreachable."""


AGMARKNET_RESOURCE_URL = os.getenv(
    "AGMARKNET_API_URL",
    "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070",
)


def fetch_authorised_agmarknet_prices(
    state_name: str,
    commodity: str = "",
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Fetch observed mandi arrivals from authorised data.gov.in AGMARKNET API."""
    api_key = (os.getenv("AGMARKNET_API_KEY") or "").strip()
    if not api_key:
        raise MarketDataUnavailableError(
            "AGMARKNET_API_KEY is not configured. Use Admin Manual Mandi Entry as the fallback."
        )

    params: dict[str, Any] = {
        "api-key": api_key,
        "format": "json",
        "limit": limit,
        "filters[state]": state_name,
    }
    if commodity:
        params["filters[commodity]"] = commodity

    try:
        resp = requests.get(AGMARKNET_RESOURCE_URL, params=params, timeout=12)
        resp.raise_for_status()
        payload = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise MarketDataUnavailableError(
            f"Unable to reach authorised AGMARKNET endpoint: {exc}"
        ) from exc

    records = payload.get("records")
    if not isinstance(records, list):
        raise MarketDataUnavailableError("Unexpected response format from AGMARKNET API.")
    return records

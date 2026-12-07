"""
RTDB services for Mandis, Price Sources, Observed Market Prices, and Freshness Indicators.

Follows docs/database/rtdb-schema.md and indexing-strategy.md:
- Primary partitioned node: `/marketPrices/{stateCode}/{yearMonth}/{priceId}`
- Fast query index: `/indexes/marketPricesByCropMarketDate/{cropId}/{mandiId}/{observedDate}/{priceId}`
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from apps.accounts.constants import STATE_NAMES
from apps.accounts.services import _audit_payload
from apps.crops.services import get_crop, get_unit, get_variety
from apps.listings.services import make_district_slug, paise_to_rupees_display
from services.firebase.exceptions import FirebaseValidationError
from services.firebase.rtdb import generate_id, read_node, update_paths, utc_now_iso
from services.market_data.agmarknet import fetch_authorised_agmarknet_prices

from .constants import STARTER_MANDIS, STARTER_PRICE_SOURCES


def compute_price_freshness(observed_date_str: str, today: date | None = None) -> dict[str, Any]:
    """
    Classify mandi price freshness based on observation date age:
    - <= 2 days: fresh ('Recent', success)
    - 3..7 days: outdated ('Outdated', warning)
    - > 7 days: stale ('Stale (>7d)', danger)
    """
    ref_date = today or datetime.now(timezone.utc).date()
    try:
        obs_date = datetime.strptime(observed_date_str, "%Y-%m-%d").date()
        age_days = max(0, (ref_date - obs_date).days)
    except (ValueError, TypeError):
        return {"freshness": "unknown", "label": "Date Unknown", "color": "secondary", "ageDays": None}

    if age_days <= 2:
        return {"freshness": "fresh", "label": "Recent", "color": "success", "ageDays": age_days}
    if age_days <= 7:
        return {
            "freshness": "outdated",
            "label": f"Outdated ({age_days}d old)",
            "color": "warning",
            "ageDays": age_days,
        }
    return {
        "freshness": "stale",
        "label": f"Stale ({age_days}d old)",
        "color": "danger",
        "ageDays": age_days,
    }


def decorate_market_price(doc: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    item = dict(doc)
    item["minPriceInr"] = paise_to_rupees_display(doc.get("minPricePaise"))
    item["maxPriceInr"] = paise_to_rupees_display(doc.get("maxPricePaise"))
    item["modalPriceInr"] = paise_to_rupees_display(doc.get("modalPricePaise"))
    fresh_meta = compute_price_freshness(doc.get("observedDate", ""), today=today)
    item["freshness"] = fresh_meta["freshness"]
    item["freshnessLabel"] = fresh_meta["label"]
    item["freshnessColor"] = fresh_meta["color"]
    item["ageDays"] = fresh_meta["ageDays"]
    return item


def list_mandis(state_code: str = "", include_inactive: bool = False) -> list[dict[str, Any]]:
    raw = read_node("/mandis") or {}
    if not isinstance(raw, dict):
        return []
    items = [v for v in raw.values() if isinstance(v, dict)]
    if not include_inactive:
        items = [m for m in items if m.get("isActive", True)]
    if state_code:
        items = [m for m in items if m.get("stateCode") == state_code]
    items.sort(key=lambda m: (m.get("stateCode", ""), m.get("marketName", "")))
    return items


def get_mandi(mandi_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/mandis/{mandi_id}")
    return doc if isinstance(doc, dict) else None


def list_price_sources(include_inactive: bool = False) -> list[dict[str, Any]]:
    raw = read_node("/priceSources") or {}
    if not isinstance(raw, dict):
        return []
    items = [v for v in raw.values() if isinstance(v, dict)]
    if not include_inactive:
        items = [s for s in items if s.get("isActive", True)]
    items.sort(key=lambda s: s.get("sourceName", ""))
    return items


def get_price_source(source_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/priceSources/{source_id}")
    return doc if isinstance(doc, dict) else None


def upsert_mandi(actor_uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    state_code = validated_data["stateCode"]
    district_name = validated_data["districtName"]
    district_slug = make_district_slug(district_name)
    mandi_id = validated_data.get("mandiId") or f"mnd_{state_code.lower()}_{district_slug}_{generate_id('m').split('_')[-1][:4]}"
    existing = get_mandi(mandi_id) or {}

    doc = {
        "schemaVersion": 1,
        "mandiId": mandi_id,
        "marketName": validated_data["marketName"].strip(),
        "agmarknetMarketCode": (validated_data.get("agmarknetMarketCode") or "").strip() or None,
        "stateCode": state_code,
        "stateName": STATE_NAMES[state_code],
        "districtName": district_name,
        "districtSlug": district_slug,
        "isActive": validated_data.get("isActive", True),
        "createdAt": existing.get("createdAt") or now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="mandi.saved",
        target_entity="mandi",
        target_id=mandi_id,
        summary=f"Saved mandi {doc['marketName']} ({state_code}/{district_name}).",
        now_iso=now,
    )
    update_paths({f"mandis/{mandi_id}": doc, audit_path: audit_doc})
    return doc


def upsert_price_source(actor_uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    source_id = validated_data.get("priceSourceId") or f"src_{validated_data['sourceCode'].lower()}"
    existing = get_price_source(source_id) or {}
    doc = {
        "schemaVersion": 1,
        "priceSourceId": source_id,
        "sourceCode": validated_data["sourceCode"],
        "sourceName": validated_data["sourceName"].strip(),
        "sourceType": validated_data["sourceType"],
        "authorityName": validated_data["authorityName"].strip(),
        "reliabilityTier": validated_data["reliabilityTier"],
        "isActive": validated_data.get("isActive", True),
        "createdAt": existing.get("createdAt") or now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="price_source.saved",
        target_entity="priceSource",
        target_id=source_id,
        summary=f"Saved price source {doc['sourceCode']} ({doc['sourceName']}).",
        now_iso=now,
    )
    update_paths({f"priceSources/{source_id}": doc, audit_path: audit_doc})
    return doc


def seed_starter_mandis_and_sources(actor_uid: str = "system_seed", actor_role: str = "admin") -> dict[str, int]:
    """Idempotently seed Punjab & Haryana mandis and official price sources (NO fabricated prices)."""
    now = utc_now_iso()
    updates: dict[str, Any] = {}
    counts = {"mandis": 0, "priceSources": 0}

    existing_sources = read_node("/priceSources") or {}
    for key, payload in STARTER_PRICE_SOURCES.items():
        if key not in existing_sources:
            updates[f"priceSources/{key}"] = {**payload, "createdAt": now, "updatedAt": now}
            counts["priceSources"] += 1

    existing_mandis = read_node("/mandis") or {}
    for key, payload in STARTER_MANDIS.items():
        if key not in existing_mandis:
            updates[f"mandis/{key}"] = {**payload, "createdAt": now, "updatedAt": now}
            counts["mandis"] += 1

    if updates:
        audit_path, audit_doc = _audit_payload(
            actor_uid=actor_uid,
            actor_role=actor_role,
            action="mandi.starter_seeded",
            target_entity="mandis",
            target_id="starter_seed",
            summary=f"Seeded starter mandis & price sources ({counts}).",
            now_iso=now,
        )
        updates[audit_path] = audit_doc
        update_paths(updates)
    return counts


def record_market_price(actor_uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    """Create a source-attributed mandi price record and update crop-market-date index atomically."""
    mandi = get_mandi(validated_data["mandiId"])
    if not mandi or not mandi.get("isActive", True):
        raise FirebaseValidationError(f"Mandi '{validated_data['mandiId']}' does not exist or is inactive.")

    crop = get_crop(validated_data["cropId"])
    if not crop or not crop.get("isActive", True):
        raise FirebaseValidationError(f"Crop '{validated_data['cropId']}' does not exist or is inactive.")

    variety_id = validated_data.get("varietyId")
    variety_name = "Other"
    if variety_id:
        variety = get_variety(variety_id)
        if not variety or variety.get("cropId") != crop["cropId"]:
            raise FirebaseValidationError("Selected variety is invalid for this crop.")
        variety_name = variety["varietyName"]

    unit = get_unit(validated_data["unitId"])
    if not unit or not unit.get("isActive", True):
        raise FirebaseValidationError(f"Unit '{validated_data['unitId']}' is invalid.")

    source = get_price_source(validated_data["priceSourceId"])
    if not source or not source.get("isActive", True):
        raise FirebaseValidationError(f"Price source '{validated_data['priceSourceId']}' is invalid.")

    now = utc_now_iso()
    observed_date = validated_data["observedDate"].strftime("%Y-%m-%d")
    year_month = observed_date[:7]
    state_code = mandi["stateCode"]
    price_id = generate_id("prc")

    doc = {
        "schemaVersion": 1,
        "priceId": price_id,
        "stateCode": state_code,
        "stateName": mandi["stateName"],
        "districtName": mandi["districtName"],
        "mandiId": mandi["mandiId"],
        "marketName": mandi["marketName"],
        "cropId": crop["cropId"],
        "cropName": crop["cropName"],
        "varietyId": variety_id,
        "varietyName": variety_name,
        "minPricePaise": validated_data["minPricePaise"],
        "maxPricePaise": validated_data["maxPricePaise"],
        "modalPricePaise": validated_data["modalPricePaise"],
        "unitId": unit["unitId"],
        "unitCode": unit["unitCode"],
        "currency": "INR",
        "observedDate": observed_date,
        "priceSourceId": source["priceSourceId"],
        "sourceCode": source["sourceCode"],
        "sourceName": source["sourceName"],
        "importedAt": now,
        "importedByUid": actor_uid,
        "verificationStatus": validated_data.get("verificationStatus", "verified"),
        "notes": validated_data.get("notes"),
    }

    index_summary = {
        "stateCode": state_code,
        "yearMonth": year_month,
        "minPricePaise": doc["minPricePaise"],
        "maxPricePaise": doc["maxPricePaise"],
        "modalPricePaise": doc["modalPricePaise"],
        "unitCode": doc["unitCode"],
        "sourceCode": doc["sourceCode"],
        "verificationStatus": doc["verificationStatus"],
    }

    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="market_price.recorded",
        target_entity="marketPrice",
        target_id=price_id,
        summary=f"Recorded {doc['cropName']} price at {doc['marketName']} for {observed_date} ({doc['sourceCode']}).",
        now_iso=now,
    )

    update_paths(
        {
            f"marketPrices/{state_code}/{year_month}/{price_id}": doc,
            f"indexes/marketPricesByCropMarketDate/{crop['cropId']}/{mandi['mandiId']}/{observed_date}/{price_id}": index_summary,
            audit_path: audit_doc,
        }
    )
    return decorate_market_price(doc)


def query_market_prices(
    state_code: str = "",
    crop_id: str = "",
    mandi_id: str = "",
    from_date: str = "",
    to_date: str = "",
    include_unverified: bool = False,
) -> list[dict[str, Any]]:
    """
    Query observed mandi prices cleanly using `/indexes/marketPricesByCropMarketDate`
    when cropId & mandiId are supplied, or reading state/month partitions otherwise.
    """
    docs: list[dict[str, Any]] = []

    if crop_id and mandi_id:
        date_tree = read_node(f"/indexes/marketPricesByCropMarketDate/{crop_id}/{mandi_id}") or {}
        if isinstance(date_tree, dict):
            for obs_date, price_entries in date_tree.items():
                if from_date and obs_date < from_date:
                    continue
                if to_date and obs_date > to_date:
                    continue
                if not isinstance(price_entries, dict):
                    continue
                for pid, summary in price_entries.items():
                    if not isinstance(summary, dict):
                        continue
                    sc = summary.get("stateCode")
                    ym = summary.get("yearMonth")
                    if sc and ym:
                        full = read_node(f"/marketPrices/{sc}/{ym}/{pid}")
                        if isinstance(full, dict):
                            docs.append(full)
    else:
        states = [state_code] if state_code in ("PB", "HR") else ["PB", "HR"]
        for sc in states:
            state_tree = read_node(f"/marketPrices/{sc}") or {}
            if not isinstance(state_tree, dict):
                continue
            for ym, month_entries in state_tree.items():
                if not isinstance(month_entries, dict):
                    continue
                for doc in month_entries.values():
                    if isinstance(doc, dict):
                        docs.append(doc)

    filtered = []
    for doc in docs:
        if not include_unverified and doc.get("verificationStatus") != "verified":
            continue
        if state_code and doc.get("stateCode") != state_code:
            continue
        if crop_id and doc.get("cropId") != crop_id:
            continue
        if mandi_id and doc.get("mandiId") != mandi_id:
            continue
        obs = doc.get("observedDate", "")
        if from_date and obs < from_date:
            continue
        if to_date and obs > to_date:
            continue
        filtered.append(decorate_market_price(doc))

    filtered.sort(key=lambda x: (x.get("observedDate", ""), x.get("importedAt", "")), reverse=True)
    return filtered


def update_market_price_verification(
    admin_user,
    state_code: str,
    year_month: str,
    price_id: str,
    new_status: str,
) -> dict[str, Any]:
    """Allow admin to verify or reject a market price entry and sync index status."""
    if new_status not in ("verified", "pending_review", "rejected"):
        raise FirebaseValidationError("Invalid market price verification status.")
    doc = read_node(f"/marketPrices/{state_code}/{year_month}/{price_id}")
    if not isinstance(doc, dict):
        raise FirebaseValidationError("Market price record not found.")

    now = utc_now_iso()
    audit_path, audit_doc = _audit_payload(
        actor_uid=admin_user.uid,
        actor_role=admin_user.role,
        action="market_price.verification_updated",
        target_entity="marketPrice",
        target_id=price_id,
        summary=f"Set verificationStatus='{new_status}' on price {price_id}.",
        now_iso=now,
    )
    update_paths(
        {
            f"marketPrices/{state_code}/{year_month}/{price_id}/verificationStatus": new_status,
            f"indexes/marketPricesByCropMarketDate/{doc['cropId']}/{doc['mandiId']}/{doc['observedDate']}/{price_id}/verificationStatus": new_status,
            audit_path: audit_doc,
        }
    )
    doc["verificationStatus"] = new_status
    return decorate_market_price(doc)


def sync_agmarknet_for_state(admin_user, state_code: str) -> dict[str, Any]:
    """Attempt authorised AGMARKNET import; never fabricates prices if unavailable."""
    state_name = STATE_NAMES.get(state_code, "Punjab")
    raw_records = fetch_authorised_agmarknet_prices(state_name=state_name, limit=25)
    return {"fetched": len(raw_records), "stateName": state_name}

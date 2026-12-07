"""RTDB services for Crop Catalogue reads, admin management, and idempotent demo seeding."""

from __future__ import annotations

from typing import Any

from apps.accounts.services import _audit_payload
from services.firebase.exceptions import FirebaseValidationError
from services.firebase.rtdb import generate_id, query_by_child, read_node, update_paths, utc_now_iso

from .constants import DEMO_CROPS, DEMO_QUALITY_GRADES, DEMO_UNITS, DEMO_VARIETIES


def _sorted_values(raw_dict: Any, include_inactive: bool = False, sort_key: str = "") -> list[dict[str, Any]]:
    if not isinstance(raw_dict, dict):
        return []
    items = [v for v in raw_dict.values() if isinstance(v, dict)]
    if not include_inactive:
        items = [v for v in items if v.get("isActive", True)]
    if sort_key:
        items.sort(key=lambda item: str(item.get(sort_key, "")).lower())
    return items


def list_units(include_inactive: bool = False) -> list[dict[str, Any]]:
    return _sorted_values(read_node("/units"), include_inactive=include_inactive, sort_key="conversionToKg")


def get_unit(unit_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/units/{unit_id}")
    return doc if isinstance(doc, dict) else None


def list_quality_grades(include_inactive: bool = False) -> list[dict[str, Any]]:
    return _sorted_values(read_node("/qualityGrades"), include_inactive=include_inactive, sort_key="gradeCode")


def get_quality_grade(grade_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/qualityGrades/{grade_id}")
    return doc if isinstance(doc, dict) else None


def list_crops(
    search: str = "",
    category: str = "",
    include_inactive: bool = False,
) -> list[dict[str, Any]]:
    """Read `/crops` and filter in-memory by English/Hindi/Punjabi name or category."""
    items = _sorted_values(read_node("/crops"), include_inactive=include_inactive, sort_key="cropName")
    if category:
        cat_clean = category.strip().lower()
        items = [c for c in items if str(c.get("category", "")).lower() == cat_clean]
    if search:
        q = search.strip().lower()
        items = [
            c
            for c in items
            if q in str(c.get("cropName", "")).lower()
            or q in str(c.get("cropCode", "")).lower()
            or q in str(c.get("localNameHi", "")).lower()
            or q in str(c.get("localNamePa", "")).lower()
        ]
    return items


def get_crop(crop_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/crops/{crop_id}")
    return doc if isinstance(doc, dict) else None


def list_varieties_for_crop(crop_id: str, include_inactive: bool = False) -> list[dict[str, Any]]:
    """Query `/cropVarieties` by `cropId` (uses `.indexOn: ['cropId']` or fallback filter)."""
    raw = query_by_child("/cropVarieties", "cropId", equal_to=crop_id)
    if not raw:
        # Fallback if mocked/unindexed read returns all varieties
        all_vars = read_node("/cropVarieties")
        if isinstance(all_vars, dict):
            raw = {
                k: v
                for k, v in all_vars.items()
                if isinstance(v, dict) and v.get("cropId") == crop_id
            }
    return _sorted_values(raw, include_inactive=include_inactive, sort_key="varietyName")


def get_variety(variety_id: str) -> dict[str, Any] | None:
    doc = read_node(f"/cropVarieties/{variety_id}")
    return doc if isinstance(doc, dict) else None


def list_all_varieties(include_inactive: bool = False) -> list[dict[str, Any]]:
    return _sorted_values(read_node("/cropVarieties"), include_inactive=include_inactive, sort_key="varietyName")


def upsert_unit(actor_uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    unit_id = validated_data.get("unitId") or f"unit_{validated_data['unitCode'].lower()}"
    existing = get_unit(unit_id) or {}
    doc = {
        "schemaVersion": 1,
        "unitId": unit_id,
        "unitCode": validated_data["unitCode"],
        "unitName": validated_data["unitName"].strip(),
        "baseUnitCode": validated_data.get("baseUnitCode", "KG"),
        "conversionToKg": validated_data["conversionToKg"],
        "isActive": validated_data.get("isActive", True),
        "createdAt": existing.get("createdAt") or now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="catalogue.unit_saved",
        target_entity="unit",
        target_id=unit_id,
        summary=f"Saved measurement unit {doc['unitCode']} ({doc['unitName']}).",
        now_iso=now,
    )
    update_paths({f"units/{unit_id}": doc, audit_path: audit_doc})
    return doc


def upsert_quality_grade(actor_uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    grade_id = validated_data.get("gradeId") or f"grd_{validated_data['gradeCode'].lower()}"
    existing = get_quality_grade(grade_id) or {}
    doc = {
        "schemaVersion": 1,
        "gradeId": grade_id,
        "gradeCode": validated_data["gradeCode"],
        "gradeName": validated_data["gradeName"].strip(),
        "description": validated_data["description"].strip(),
        "maxMoisturePercent": validated_data.get("maxMoisturePercent"),
        "maxForeignMatterPercent": validated_data.get("maxForeignMatterPercent"),
        "isActive": validated_data.get("isActive", True),
        "createdAt": existing.get("createdAt") or now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="catalogue.grade_saved",
        target_entity="qualityGrade",
        target_id=grade_id,
        summary=f"Saved quality grade {doc['gradeCode']}.",
        now_iso=now,
    )
    update_paths({f"qualityGrades/{grade_id}": doc, audit_path: audit_doc})
    return doc


def upsert_crop(actor_uid: str, actor_role: str, validated_data: dict[str, Any], crop_id: str | None = None) -> dict[str, Any]:
    now = utc_now_iso()
    unit_id = validated_data["defaultUnitId"]
    unit_doc = get_unit(unit_id)
    if not unit_doc or not unit_doc.get("isActive", True):
        raise FirebaseValidationError(f"Default unit '{unit_id}' does not exist or is inactive.")

    resolved_id = crop_id or validated_data.get("cropId") or f"crop_{validated_data['cropCode'].lower()}"
    existing = get_crop(resolved_id) or {}
    doc = {
        "schemaVersion": 1,
        "cropId": resolved_id,
        "cropCode": validated_data["cropCode"],
        "cropName": validated_data["cropName"].strip(),
        "localNameHi": (validated_data.get("localNameHi") or "").strip(),
        "localNamePa": (validated_data.get("localNamePa") or "").strip(),
        "category": validated_data["category"],
        "defaultUnitId": unit_id,
        "defaultUnitCode": unit_doc["unitCode"],
        "agmarknetCommodityName": (validated_data.get("agmarknetCommodityName") or "").strip() or None,
        "isActive": validated_data.get("isActive", True),
        "createdAt": existing.get("createdAt") or now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="catalogue.crop_saved",
        target_entity="crop",
        target_id=resolved_id,
        summary=f"Saved crop {doc['cropName']} ({doc['cropCode']}).",
        now_iso=now,
    )
    update_paths({f"crops/{resolved_id}": doc, audit_path: audit_doc})
    return doc


def upsert_variety(actor_uid: str, actor_role: str, validated_data: dict[str, Any]) -> dict[str, Any]:
    now = utc_now_iso()
    crop_id = validated_data["cropId"]
    crop_doc = get_crop(crop_id)
    if not crop_doc:
        raise FirebaseValidationError(f"Parent crop '{crop_id}' does not exist.")

    variety_id = validated_data.get("varietyId") or generate_id("var")
    existing = get_variety(variety_id) or {}
    doc = {
        "schemaVersion": 1,
        "varietyId": variety_id,
        "cropId": crop_id,
        "varietyCode": validated_data["varietyCode"].strip(),
        "varietyName": validated_data["varietyName"].strip(),
        "typicalSeason": validated_data["typicalSeason"],
        "agmarknetVarietyName": (validated_data.get("agmarknetVarietyName") or "").strip() or None,
        "isActive": validated_data.get("isActive", True),
        "createdAt": existing.get("createdAt") or now,
        "updatedAt": now,
    }
    audit_path, audit_doc = _audit_payload(
        actor_uid=actor_uid,
        actor_role=actor_role,
        action="catalogue.variety_saved",
        target_entity="cropVariety",
        target_id=variety_id,
        summary=f"Saved variety {doc['varietyName']} for crop {crop_id}.",
        now_iso=now,
    )
    update_paths({f"cropVarieties/{variety_id}": doc, audit_path: audit_doc})
    return doc


def seed_demo_catalogue(actor_uid: str = "system_seed", actor_role: str = "admin") -> dict[str, int]:
    """
    Idempotently seed starter demo crops, varieties, units, and quality grades.

    Only inserts records whose keys do NOT already exist in RTDB so rerunning
    never duplicates data or overwrites admin customizations.
    """
    now = utc_now_iso()
    updates: dict[str, Any] = {}
    counts = {"units": 0, "qualityGrades": 0, "crops": 0, "cropVarieties": 0}

    existing_units = read_node("/units") or {}
    for key, payload in DEMO_UNITS.items():
        if key not in existing_units:
            updates[f"units/{key}"] = {**payload, "createdAt": now, "updatedAt": now}
            counts["units"] += 1

    existing_grades = read_node("/qualityGrades") or {}
    for key, payload in DEMO_QUALITY_GRADES.items():
        if key not in existing_grades:
            updates[f"qualityGrades/{key}"] = {**payload, "createdAt": now, "updatedAt": now}
            counts["qualityGrades"] += 1

    existing_crops = read_node("/crops") or {}
    for key, payload in DEMO_CROPS.items():
        if key not in existing_crops:
            updates[f"crops/{key}"] = {**payload, "createdAt": now, "updatedAt": now}
            counts["crops"] += 1

    existing_varieties = read_node("/cropVarieties") or {}
    for key, payload in DEMO_VARIETIES.items():
        if key not in existing_varieties:
            updates[f"cropVarieties/{key}"] = {**payload, "createdAt": now, "updatedAt": now}
            counts["cropVarieties"] += 1

    if updates:
        audit_path, audit_doc = _audit_payload(
            actor_uid=actor_uid,
            actor_role=actor_role,
            action="catalogue.demo_seeded",
            target_entity="catalogue",
            target_id="demo_seed",
            summary=f"Seeded starter demo catalogue ({counts}).",
            now_iso=now,
        )
        updates[audit_path] = audit_doc
        update_paths(updates)

    return counts

"""Reference mandis and official price sources for Punjab and Haryana."""

from __future__ import annotations

SOURCE_CODES = ("AGMARKNET_API", "ADMIN_MANUAL", "STATE_MANDI_BOARD")
SOURCE_TYPES = ("automated_api", "manual_fallback")
RELIABILITY_TIERS = ("primary_official", "secondary_official", "admin_verified")
PRICE_VERIFICATION_STATUSES = ("verified", "pending_review", "rejected")

STARTER_PRICE_SOURCES = {
    "src_agmarknet": {
        "schemaVersion": 1,
        "priceSourceId": "src_agmarknet",
        "sourceCode": "AGMARKNET_API",
        "sourceName": "AGMARKNET Portal (Govt. of India)",
        "sourceType": "automated_api",
        "authorityName": "Directorate of Marketing & Inspection (DMI), MoA&FW",
        "reliabilityTier": "primary_official",
        "isActive": True,
    },
    "src_admin_manual": {
        "schemaVersion": 1,
        "priceSourceId": "src_admin_manual",
        "sourceCode": "ADMIN_MANUAL",
        "sourceName": "Admin Verified Mandi Entry",
        "sourceType": "manual_fallback",
        "authorityName": "KisanSetu Platform Administrator",
        "reliabilityTier": "admin_verified",
        "isActive": True,
    },
    "src_state_mandi_board": {
        "schemaVersion": 1,
        "priceSourceId": "src_state_mandi_board",
        "sourceCode": "STATE_MANDI_BOARD",
        "sourceName": "Punjab / Haryana State Agricultural Marketing Board",
        "sourceType": "manual_fallback",
        "authorityName": "Punjab Mandi Board / HSAMB",
        "reliabilityTier": "secondary_official",
        "isActive": True,
    },
}

STARTER_MANDIS = {
    "mnd_pb_khanna": {
        "schemaVersion": 1,
        "mandiId": "mnd_pb_khanna",
        "marketName": "Khanna Grain Market",
        "agmarknetMarketCode": "PB_KHANNA",
        "stateCode": "PB",
        "stateName": "Punjab",
        "districtName": "Ludhiana",
        "districtSlug": "ludhiana",
        "isActive": True,
    },
    "mnd_pb_ludhiana": {
        "schemaVersion": 1,
        "mandiId": "mnd_pb_ludhiana",
        "marketName": "Ludhiana Gill Road Grain Market",
        "agmarknetMarketCode": "PB_LUDHIANA",
        "stateCode": "PB",
        "stateName": "Punjab",
        "districtName": "Ludhiana",
        "districtSlug": "ludhiana",
        "isActive": True,
    },
    "mnd_pb_bathinda": {
        "schemaVersion": 1,
        "mandiId": "mnd_pb_bathinda",
        "marketName": "Bathinda New Grain Market",
        "agmarknetMarketCode": "PB_BATHINDA",
        "stateCode": "PB",
        "stateName": "Punjab",
        "districtName": "Bathinda",
        "districtSlug": "bathinda",
        "isActive": True,
    },
    "mnd_hr_karnal": {
        "schemaVersion": 1,
        "mandiId": "mnd_hr_karnal",
        "marketName": "Karnal New Grain Market",
        "agmarknetMarketCode": "HR_KARNAL",
        "stateCode": "HR",
        "stateName": "Haryana",
        "districtName": "Karnal",
        "districtSlug": "karnal",
        "isActive": True,
    },
    "mnd_hr_ambala": {
        "schemaVersion": 1,
        "mandiId": "mnd_hr_ambala",
        "marketName": "Ambala City Grain Market",
        "agmarknetMarketCode": "HR_AMBALA",
        "stateCode": "HR",
        "stateName": "Haryana",
        "districtName": "Ambala",
        "districtSlug": "ambala",
        "isActive": True,
    },
    "mnd_hr_sirsa": {
        "schemaVersion": 1,
        "mandiId": "mnd_hr_sirsa",
        "marketName": "Sirsa Anaj Mandi",
        "agmarknetMarketCode": "HR_SIRSA",
        "stateCode": "HR",
        "stateName": "Haryana",
        "districtName": "Sirsa",
        "districtSlug": "sirsa",
        "isActive": True,
    },
}

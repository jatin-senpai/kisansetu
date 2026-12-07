"""Account, role, geography, and session constants aligned with docs/database/data-dictionary.md."""

VALID_ROLES = ("farmer", "buyer", "fpo_operator", "transporter", "admin")
PUBLIC_REGISTRATION_ROLES = ("farmer", "buyer", "fpo_operator", "transporter")

ROLE_DISPLAY_NAMES = {
    "farmer": "Farmer",
    "buyer": "Buyer / Miller",
    "fpo_operator": "FPO Operator",
    "transporter": "Transporter",
    "admin": "Administrator",
}

ROLE_DASHBOARD_URLS = {
    "farmer": "profiles:farmer_dashboard",
    "buyer": "profiles:buyer_dashboard",
    "fpo_operator": "organisations:fpo_dashboard",
    "transporter": "profiles:transporter_dashboard",
    "admin": "accounts:admin_dashboard",
}

STATE_NAMES = {
    "PB": "Punjab",
    "HR": "Haryana",
}

VALID_LANGUAGES = ("en", "hi", "pa")

# Canonical district lists for Punjab & Haryana scope validation.
PUNJAB_DISTRICTS = {
    "Amritsar",
    "Barnala",
    "Bathinda",
    "Faridkot",
    "Fatehgarh Sahib",
    "Fazilka",
    "Ferozepur",
    "Gurdaspur",
    "Hoshiarpur",
    "Jalandhar",
    "Kapurthala",
    "Ludhiana",
    "Malerkotla",
    "Mansa",
    "Moga",
    "Pathankot",
    "Patiala",
    "Rupnagar",
    "Sahibzada Ajit Singh Nagar",
    "Sangrur",
    "Shahid Bhagat Singh Nagar",
    "Sri Muktsar Sahib",
    "Tarn Taran",
}

HARYANA_DISTRICTS = {
    "Ambala",
    "Bhiwani",
    "Charkhi Dadri",
    "Faridabad",
    "Fatehabad",
    "Gurugram",
    "Hisar",
    "Jhajjar",
    "Jind",
    "Kaithal",
    "Karnal",
    "Kurukshetra",
    "Mahendragarh",
    "Nuh",
    "Palwal",
    "Panchkula",
    "Panipat",
    "Rewari",
    "Rohtak",
    "Sirsa",
    "Sonipat",
    "Yamunanagar",
}

DISTRICTS_BY_STATE = {
    "PB": PUNJAB_DISTRICTS,
    "HR": HARYANA_DISTRICTS,
}

SESSION_COOKIE_NAME = "ks_session"
SESSION_COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24  # 24 hours

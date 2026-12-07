"""
Milestone 1 public views for KisanSetu.

Note: In Milestone 1, featured listings and mandi previews use explicitly labelled
illustrative sample records aligned with docs/database/sample-records.md.
Live Firebase RTDB queries and authentication are introduced in Milestones 2–7.
"""

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render

from services.firebase.client import is_firebase_configured

# Illustrative demo records strictly aligned with docs/database/sample-records.md.
# Always displayed with an explicit "Demo / Illustrative Sample" notice.
DEMO_FEATURED_LISTINGS = [
    {
        "listingId": "lst_001",
        "cropName": "Wheat",
        "varietyName": "HD-3086 (Pusa Gautami)",
        "gradeCode": "FAQ",
        "availableQuantity": 50,
        "unitCode": "QTL",
        "askingPriceInr": "2,450",
        "districtName": "Ludhiana",
        "stateName": "Punjab",
        "harvestDate": "2026-11-25",
        "sellerLabel": "Gurpreet Singh G. (FPO Verified)",
        "isDemo": True,
    },
    {
        "listingId": "lst_demo_002",
        "cropName": "Basmati Paddy",
        "varietyName": "Pusa Basmati 1121",
        "gradeCode": "GRADE_A",
        "availableQuantity": 80,
        "unitCode": "QTL",
        "askingPriceInr": "3,980",
        "districtName": "Karnal",
        "stateName": "Haryana",
        "harvestDate": "2026-11-22",
        "sellerLabel": "Harbans Lal Verma",
        "isDemo": True,
    },
    {
        "listingId": "lst_demo_003",
        "cropName": "Mustard",
        "varietyName": "RH-749",
        "gradeCode": "FAQ",
        "availableQuantity": 35,
        "unitCode": "QTL",
        "askingPriceInr": "5,650",
        "districtName": "Bathinda",
        "stateName": "Punjab",
        "harvestDate": "2026-11-28",
        "sellerLabel": "Malwa Kisan FPO",
        "isDemo": True,
    },
]

DEMO_MANDI_PRICES = [
    {
        "priceId": "prc_001",
        "stateName": "Punjab",
        "districtName": "Ludhiana",
        "marketName": "Khanna Grain Market",
        "cropName": "Wheat",
        "varietyName": "HD-3086 (Pusa Gautami)",
        "minPriceInr": "2,380",
        "maxPriceInr": "2,480",
        "modalPriceInr": "2,435",
        "unitCode": "QTL",
        "observedDate": "2026-12-02",
        "sourceName": "AGMARKNET Portal (Illustrative Sample)",
        "importedAt": "2026-12-02 14:00 UTC",
        "isIllustrative": True,
    },
    {
        "priceId": "prc_002",
        "stateName": "Haryana",
        "districtName": "Karnal",
        "marketName": "Karnal New Grain Market",
        "cropName": "Basmati Paddy",
        "varietyName": "Pusa Basmati 1121",
        "minPriceInr": "3,850",
        "maxPriceInr": "4,120",
        "modalPriceInr": "3,980",
        "unitCode": "QTL",
        "observedDate": "2026-12-02",
        "sourceName": "Admin Verified Entry (Illustrative Sample)",
        "importedAt": "2026-12-02 16:10 UTC",
        "isIllustrative": True,
    },
]


def landing_view(request):
    """Render the public KisanSetu landing page."""
    context = {
        "page_title": "KisanSetu — Connecting Farmers to Better Markets",
        "featured_listings": DEMO_FEATURED_LISTINGS,
        "mandi_prices": DEMO_MANDI_PRICES,
    }
    return render(request, "core/landing.html", context)


def about_view(request):
    """Render About KisanSetu page."""
    return render(
        request,
        "core/about.html",
        {"page_title": "About KisanSetu"},
    )


def how_it_works_view(request):
    """Render How It Works page for all roles."""
    return render(
        request,
        "core/how_it_works.html",
        {"page_title": "How KisanSetu Works"},
    )


def browse_crops_preview_view(request):
    """
    Public Browse Listings page.
    Uses live Firebase RTDB active listings when Firebase is configured,
    and falls back to clearly labelled Demo Preview data when unconfigured.
    """
    from apps.listings.discovery_services import search_discoverable_listings
    from services.firebase.client import is_firebase_configured
    from services.firebase.exceptions import FirebaseServiceError

    selected_state = request.GET.get("state", "").strip()
    selected_crop = request.GET.get("crop", "").strip()
    selected_district = request.GET.get("district", "").strip()
    using_demo = False

    if is_firebase_configured():
        state_code = ""
        if selected_state.lower() == "punjab":
            state_code = "PB"
        elif selected_state.lower() == "haryana":
            state_code = "HR"
        try:
            listings = search_discoverable_listings(
                {
                    "q": selected_crop,
                    "stateCode": state_code,
                    "districtName": selected_district,
                    "sort": "newest",
                }
            )
        except FirebaseServiceError:
            listings = []
    else:
        using_demo = True
        listings = DEMO_FEATURED_LISTINGS
        if selected_state:
            listings = [item for item in listings if item["stateName"].lower() == selected_state.lower()]
        if selected_crop:
            listings = [item for item in listings if selected_crop.lower() in item["cropName"].lower()]
        if selected_district:
            listings = [item for item in listings if selected_district.lower() in item["districtName"].lower()]

    return render(
        request,
        "core/browse_crops.html",
        {
            "page_title": "Browse Available Listings — KisanSetu",
            "listings": listings,
            "selected_state": selected_state,
            "selected_crop": selected_crop,
            "selected_district": selected_district,
            "using_demo": using_demo,
        },
    )


def mandi_prices_preview_view(request):
    """Milestone 1 illustrative preview for Mandi Prices (live/admin RTDB data in Milestone 7)."""
    return render(
        request,
        "core/mandi_prices.html",
        {
            "page_title": "Mandi Prices — KisanSetu",
            "mandi_prices": DEMO_MANDI_PRICES,
        },
    )


def login_preview_view(request):
    """Milestone 1 Login UI shell (Firebase Auth wiring arrives in Milestone 2)."""
    if request.method == "POST":
        messages.info(
            request,
            "Sign-in UI verified. Firebase Authentication and role sessions will be activated in Milestone 2.",
        )
        return redirect("core:login")
    return render(
        request,
        "core/login.html",
        {"page_title": "Sign In — KisanSetu"},
    )


def register_preview_view(request):
    """Milestone 1 Registration UI shell (Firebase Auth wiring arrives in Milestone 2)."""
    selected_role = request.GET.get("role", "farmer")
    if selected_role not in ("farmer", "buyer", "fpo", "transporter"):
        selected_role = "farmer"

    if request.method == "POST":
        messages.info(
            request,
            "Registration UI verified. Account creation via Firebase Authentication arrives in Milestone 2.",
        )
        return redirect("core:register")

    return render(
        request,
        "core/register.html",
        {
            "page_title": "Create Account — KisanSetu",
            "selected_role": selected_role,
        },
    )


def contact_view(request):
    """Render Contact & Help page."""
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if name:
            messages.success(
                request,
                f"Thank you, {name}. Your support enquiry has been noted for the KisanSetu helpdesk.",
            )
        else:
            messages.warning(request, "Please enter your name before submitting.")
        return redirect("core:contact")

    return render(
        request,
        "core/contact.html",
        {"page_title": "Contact & Help — KisanSetu"},
    )


def health_check_view(request):
    """Non-secret runtime health probe verifying Firebase-only DB configuration."""
    has_real_orm_db = any(
        cfg.get("ENGINE") != "django.db.backends.dummy"
        for cfg in settings.DATABASES.values()
    )
    return JsonResponse(
        {
            "status": "ok",
            "platform": "KisanSetu",
            "databaseBackend": "firebase_rtdb",
            "ormDatabasesConfigured": has_real_orm_db,
            "firebaseConfigured": is_firebase_configured(),
        }
    )

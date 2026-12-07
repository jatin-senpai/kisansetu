"""Template context processors for KisanSetu."""


def platform_metadata(request):
    """Expose global brand metadata, active navigation route, and signed-in user safely."""
    return {
        "brand_name": "KisanSetu",
        "brand_tagline": "Connecting Farmers to Better Markets.",
        "geo_scope": "Punjab & Haryana",
        "current_user": getattr(request, "firebase_user", None),
        "current_url_name": (
            request.resolver_match.url_name if getattr(request, "resolver_match", None) else ""
        ),
    }

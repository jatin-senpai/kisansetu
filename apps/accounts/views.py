"""Web template views for Firebase Authentication, logout, dashboard routing, and Admin portal."""

from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from services.firebase.client import get_firebase_status
from services.firebase.exceptions import (
    FirebaseAuthError,
    FirebaseConflictError,
    FirebaseConnectionError,
    FirebaseNotConfiguredError,
)

from .constants import DISTRICTS_BY_STATE, PUBLIC_REGISTRATION_ROLES, ROLE_DISPLAY_NAMES
from .permissions import firebase_login_required, role_required
from .serializers import LoginSerializer, RegisterSerializer
from .services import (
    attach_session_cookie,
    clear_session_cookie,
    login_with_credentials,
    logout_user,
    register_user,
)


def _flatten_serializer_errors(errors: dict) -> list[str]:
    messages_list = []
    for field, errs in errors.items():
        label = "Error" if field == "non_field_errors" else field
        if isinstance(errs, (list, tuple)):
            for err in errs:
                messages_list.append(f"{label}: {err}")
        else:
            messages_list.append(f"{label}: {errs}")
    return messages_list


def login_view(request):
    """Render and process KisanSetu sign-in using Firebase Identity Toolkit + Session Cookies."""
    existing_user = getattr(request, "firebase_user", None)
    if existing_user is not None:
        return redirect(existing_user.dashboard_url_name)

    form_data = {"email": ""}
    if request.method == "POST":
        form_data["email"] = request.POST.get("email", "").strip()
        serializer = LoginSerializer(data=request.POST)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                result = login_with_credentials(
                    email=serializer.validated_data["email"],
                    password=serializer.validated_data["password"],
                )
                user = result["user"]
                response = redirect(user.dashboard_url_name)
                attach_session_cookie(response, result["session_cookie"], settings.DEBUG)
                messages.success(request, f"Welcome back, {user.display_name}.")
                return response
            except FirebaseNotConfiguredError as exc:
                messages.warning(request, str(exc))
            except FirebaseAuthError as exc:
                messages.error(request, str(exc))
            except FirebaseConnectionError:
                messages.error(
                    request,
                    "Unable to reach Firebase Authentication right now. Please try again shortly.",
                )

    return render(
        request,
        "core/login.html",
        {
            "page_title": "Sign In — KisanSetu",
            "form_data": form_data,
            "firebase_configured": get_firebase_status(check_live=False)["configured"],
        },
    )


def register_view(request):
    """Render and process KisanSetu account registration with server-side validation."""
    existing_user = getattr(request, "firebase_user", None)
    if existing_user is not None:
        return redirect(existing_user.dashboard_url_name)

    selected_role = request.GET.get("role", "farmer")
    if selected_role not in PUBLIC_REGISTRATION_ROLES:
        selected_role = "farmer"

    form_data = {
        "role": selected_role,
        "stateCode": "PB",
        "fullName": "",
        "username": "",
        "districtName": "",
        "phoneNumber": "",
        "email": "",
        "preferredLanguage": "en",
    }

    if request.method == "POST":
        for key in form_data:
            if key in request.POST:
                form_data[key] = request.POST.get(key, "").strip()
        selected_role = form_data["role"]

        serializer = RegisterSerializer(data=request.POST)
        if not serializer.is_valid():
            for msg in _flatten_serializer_errors(serializer.errors):
                messages.error(request, msg)
        else:
            try:
                result = register_user(serializer.validated_data)
                user = result["user"]
                response = redirect(user.dashboard_url_name)
                attach_session_cookie(response, result["session_cookie"], settings.DEBUG)
                messages.success(
                    request,
                    f"Account created for {user.display_name} ({user.role_label}). Complete your profile below.",
                )
                return response
            except FirebaseNotConfiguredError as exc:
                messages.warning(request, str(exc))
            except (FirebaseConflictError, FirebaseAuthError) as exc:
                messages.error(request, str(exc))
            except FirebaseConnectionError:
                messages.error(
                    request,
                    "Unable to reach Firebase right now. Please verify your network and configuration.",
                )

    return render(
        request,
        "core/register.html",
        {
            "page_title": "Create Account — KisanSetu",
            "selected_role": selected_role,
            "form_data": form_data,
            "punjab_districts": sorted(DISTRICTS_BY_STATE["PB"]),
            "haryana_districts": sorted(DISTRICTS_BY_STATE["HR"]),
            "firebase_configured": get_firebase_status(check_live=False)["configured"],
        },
    )


@require_POST
def logout_view(request):
    """Invalidate Firebase refresh tokens/session cookies and clear browser cookie."""
    user = getattr(request, "firebase_user", None)
    if user is not None:
        try:
            logout_user(user)
        except Exception:  # noqa: BLE001 - still clear local cookie even if Firebase revoke fails
            pass
    response = redirect("core:landing")
    clear_session_cookie(response)
    messages.info(request, "You have been signed out securely.")
    return response


@firebase_login_required
def dashboard_redirect_view(request):
    """Redirect authenticated user to their role-specific dashboard."""
    return redirect(request.firebase_user.dashboard_url_name)


@role_required("admin")
def admin_dashboard_view(request):
    """Admin-only overview dashboard (Milestone 7)."""
    from .admin_services import get_admin_overview_stats

    firebase_status = get_firebase_status(check_live=True)
    stats = {}
    if firebase_status["configured"]:
        try:
            stats = get_admin_overview_stats()
        except Exception:  # noqa: BLE001
            stats = {}
    return render(
        request,
        "dashboards/admin_dashboard.html",
        {
            "page_title": "Admin Dashboard — KisanSetu",
            "firebase_status": firebase_status,
            "stats": stats,
            "role_labels": ROLE_DISPLAY_NAMES,
            "profile_complete": True,
        },
    )

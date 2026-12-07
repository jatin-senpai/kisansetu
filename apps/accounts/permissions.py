"""Reusable server-side RBAC and ownership permission checks for Web & DRF views."""

from __future__ import annotations

from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from rest_framework.permissions import BasePermission


def ensure_owner_or_admin(user, owner_uid: str) -> None:
    """
    Prevent cross-user data access by checking ownership server-side.

    Raises PermissionDenied unless `user.uid == owner_uid` or `user.role == 'admin'`.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        raise PermissionDenied("Authentication is required.")
    if user.role == "admin":
        return
    if user.uid != owner_uid:
        raise PermissionDenied("You do not have permission to access another user's record.")


def firebase_login_required(view_func):
    """Redirect unauthenticated web visitors to the sign-in page."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = getattr(request, "firebase_user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            messages.warning(request, "Please sign in to access that page.")
            return redirect("accounts:login")
        return view_func(request, *args, **kwargs)

    return _wrapped


def role_required(*allowed_roles: str):
    """Enforce server-side role authorization on Django template views."""

    def decorator(view_func):
        @wraps(view_func)
        @firebase_login_required
        def _wrapped(request, *args, **kwargs):
            user = request.firebase_user
            if user.role not in allowed_roles:
                raise PermissionDenied("Your account role does not have access to this workspace.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


class IsFirebaseAuthenticated(BasePermission):
    """DRF permission allowing only verified, active Firebase users."""

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        return bool(user and getattr(user, "is_authenticated", False))


class HasAllowedRole(BasePermission):
    """DRF base permission checking `view.allowed_roles` or subclass `required_roles`."""

    required_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False
        allowed = getattr(view, "allowed_roles", self.required_roles)
        return user.role in allowed


class IsFarmer(HasAllowedRole):
    required_roles = ("farmer",)


class IsBuyer(HasAllowedRole):
    required_roles = ("buyer",)


class IsFPOOperator(HasAllowedRole):
    required_roles = ("fpo_operator",)


class IsTransporter(HasAllowedRole):
    required_roles = ("transporter",)


class IsPlatformAdmin(HasAllowedRole):
    required_roles = ("admin",)


class IsOwnerOrAdmin(IsFirebaseAuthenticated):
    """Object/URL-level ownership guard for DRF endpoints accepting `uid` kwargs."""

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        target_uid = view.kwargs.get("uid")
        if target_uid and request.user.role != "admin" and request.user.uid != target_uid:
            return False
        return True

"""DRF JSON API endpoints for Firebase Authentication, Session Exchange, and Health."""

from __future__ import annotations

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from services.firebase.client import get_firebase_status
from services.firebase.exceptions import (
    FirebaseAuthError,
    FirebaseConflictError,
    FirebaseConnectionError,
    FirebaseNotConfiguredError,
)

from .permissions import IsFirebaseAuthenticated, IsPlatformAdmin
from .serializers import LoginSerializer, RegisterSerializer, SessionExchangeSerializer
from .services import (
    attach_session_cookie,
    clear_session_cookie,
    exchange_id_token_for_session,
    login_with_credentials,
    logout_user,
    register_user,
)


def _user_summary(user) -> dict:
    return {
        "uid": user.uid,
        "username": user.username,
        "fullName": user.full_name,
        "displayName": user.display_name,
        "email": user.email,
        "role": user.role,
        "roleLabel": user.role_label,
        "accountStatus": user.account_status,
        "verificationStatus": user.verification_status,
        "stateCode": user.state_code,
        "stateName": user.state_name,
        "districtName": user.district_name,
        "orgId": user.org_id,
    }


class RegisterAPIView(APIView):
    """POST /api/auth/register/ — Register a new user in Firebase Auth + RTDB."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = register_user(serializer.validated_data)
        except FirebaseNotConfiguredError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except FirebaseConflictError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except FirebaseAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except FirebaseConnectionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        response = Response(
            {
                "user": _user_summary(result["user"]),
                "idToken": result["id_token"],
            },
            status=status.HTTP_201_CREATED,
        )
        attach_session_cookie(response, result["session_cookie"], settings.DEBUG)
        return response


class LoginAPIView(APIView):
    """POST /api/auth/login/ — Verify credentials via Firebase Auth and issue session cookie."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = login_with_credentials(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
            )
        except FirebaseNotConfiguredError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except FirebaseAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        except FirebaseConnectionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        response = Response(
            {
                "user": _user_summary(result["user"]),
                "idToken": result["id_token"],
            },
            status=status.HTTP_200_OK,
        )
        attach_session_cookie(response, result["session_cookie"], settings.DEBUG)
        return response


class SessionExchangeAPIView(APIView):
    """POST /api/auth/session/ — Exchange a client-obtained Firebase ID Token for an HTTP-only session cookie."""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SessionExchangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = exchange_id_token_for_session(serializer.validated_data["idToken"])
        except FirebaseNotConfiguredError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except FirebaseAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
        except FirebaseConnectionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        response = Response({"user": _user_summary(result["user"])}, status=status.HTTP_200_OK)
        attach_session_cookie(response, result["session_cookie"], settings.DEBUG)
        return response


class LogoutAPIView(APIView):
    """POST /api/auth/logout/ — Revoke Firebase tokens and clear HTTP-only session cookie."""

    permission_classes = [IsFirebaseAuthenticated]

    def post(self, request):
        try:
            logout_user(request.user)
        except FirebaseConnectionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        response = Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)
        clear_session_cookie(response)
        return response


class MeAPIView(APIView):
    """GET /api/auth/me/ — Return authenticated user's identity and role."""

    permission_classes = [IsFirebaseAuthenticated]

    def get(self, request):
        return Response({"user": _user_summary(request.user)}, status=status.HTTP_200_OK)


class FirebaseHealthAPIView(APIView):
    """GET /api/auth/health/ — Admin-only Firebase RTDB connectivity check."""

    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        return Response(get_firebase_status(check_live=True), status=status.HTTP_200_OK)

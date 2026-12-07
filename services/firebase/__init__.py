"""Firebase Admin SDK and Realtime Database service layer."""

from .client import (
    get_firebase_app,
    get_firebase_status,
    is_firebase_configured,
    reset_firebase_app_for_tests,
    verify_rtdb_connection,
)
from .exceptions import (
    FirebaseAuthError,
    FirebaseConflictError,
    FirebaseConnectionError,
    FirebaseNotConfiguredError,
    FirebaseServiceError,
    FirebaseValidationError,
)

__all__ = [
    "FirebaseAuthError",
    "FirebaseConflictError",
    "FirebaseConnectionError",
    "FirebaseNotConfiguredError",
    "FirebaseServiceError",
    "FirebaseValidationError",
    "get_firebase_app",
    "get_firebase_status",
    "is_firebase_configured",
    "reset_firebase_app_for_tests",
    "verify_rtdb_connection",
]

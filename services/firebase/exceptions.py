"""Custom exceptions for the Firebase service layer."""


class FirebaseServiceError(Exception):
    """Base exception for Firebase Admin / RTDB errors."""


class FirebaseNotConfiguredError(FirebaseServiceError):
    """Raised when required Firebase environment variables or credentials are missing."""


class FirebaseConnectionError(FirebaseServiceError):
    """Raised when Firebase Admin SDK cannot reach RTDB or Auth services."""


class FirebaseAuthError(FirebaseServiceError):
    """Raised on invalid credentials, expired/revoked tokens, or auth failures."""

    def __init__(self, message: str, code: str = "auth_error"):
        super().__init__(message)
        self.code = code


class FirebaseValidationError(FirebaseServiceError):
    """Raised when input data violates schema or business rules."""


class FirebaseConflictError(FirebaseServiceError):
    """Raised when a duplicate record or transaction conflict occurs."""

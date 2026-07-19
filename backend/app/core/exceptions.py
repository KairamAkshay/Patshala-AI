"""
Patshala AI — Application Exception Hierarchy

Centralized exception definitions for consistent error handling across the API.
Each exception maps to an HTTP status code and structured error response.
"""


class PatshalaError(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class NotFoundError(PatshalaError):
    """Resource not found (404)."""

    def __init__(self, resource: str, identifier: str | None = None):
        detail = f"{resource} not found"
        if identifier:
            detail = f"{resource} with id '{identifier}' not found"
        super().__init__(detail, status_code=404)


class ValidationError(PatshalaError):
    """Request validation failed (422)."""

    def __init__(self, message: str):
        super().__init__(message, status_code=422)


class AuthenticationError(PatshalaError):
    """Authentication failed (401)."""

    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, status_code=401)


class AuthorizationError(PatshalaError):
    """Insufficient permissions (403)."""

    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(message, status_code=403)


class FileProcessingError(PatshalaError):
    """File processing failed (422)."""

    def __init__(self, message: str):
        super().__init__(message, status_code=422)


class AIServiceError(PatshalaError):
    """AI service call failed (502)."""

    def __init__(self, message: str = "AI service temporarily unavailable"):
        super().__init__(message, status_code=502)


class RateLimitError(PatshalaError):
    """Rate limit exceeded (429)."""

    def __init__(self, message: str = "Rate limit exceeded. Please try again later."):
        super().__init__(message, status_code=429)

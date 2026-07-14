"""Custom exception hierarchy used across the application."""

from __future__ import annotations

from typing import Any


class AppException(Exception):
    """Base application exception.

    All domain exceptions derive from this so the API layer can translate them
    into structured JSON error responses with a stable ``code`` and HTTP status.
    """

    status_code: int = 500
    code: str = "internal_error"
    message: str = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.message
        self.code = code or self.code
        self.status_code = status_code or self.status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }


class NotFoundError(AppException):
    status_code = 404
    code = "not_found"
    message = "The requested resource was not found."


class AuthenticationError(AppException):
    status_code = 401
    code = "authentication_error"
    message = "Missing or invalid credentials."


class AuthorizationError(AppException):
    status_code = 403
    code = "authorization_error"
    message = "You do not have access to this resource."


class ValidationError(AppException):
    status_code = 422
    code = "validation_error"
    message = "The request payload is invalid."


class RateLimitError(AppException):
    status_code = 429
    code = "rate_limit_exceeded"
    message = "Rate limit exceeded. Please retry later."


class ModerationError(AppException):
    status_code = 400
    code = "content_moderated"
    message = "The message was blocked by content moderation."


class ProviderError(AppException):
    status_code = 502
    code = "provider_error"
    message = "The upstream LLM provider returned an error."


class AllProvidersFailedError(ProviderError):
    code = "all_providers_failed"
    message = "All configured LLM providers failed to respond."

"""Custom application exceptions for clean HTTP error responses."""

from __future__ import annotations


class AppError(Exception):
    """Base application error carrying HTTP status code and safe client message."""

    status_code: int = 400
    error_code: str = "bad_request"

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.message = message
        self.details = details or {}


class ValidationError(AppError):
    status_code = 400
    error_code = "validation_error"


class NotFoundError(AppError):
    status_code = 404
    error_code = "not_found"


class ConfigurationError(AppError):
    status_code = 503
    error_code = "configuration_error"


class ExternalServiceError(AppError):
    status_code = 502
    error_code = "external_service_error"


class RateLimitError(AppError):
    status_code = 429
    error_code = "rate_limit_exceeded"


class UnauthorizedError(AppError):
    status_code = 401
    error_code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    error_code = "forbidden"

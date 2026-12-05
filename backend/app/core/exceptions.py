"""Application domain exceptions mapped to structured HTTP error responses."""

from typing import Any


class AppError(Exception):
    """Base error carrying HTTP status, machine-readable code, and detail payload."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.extra = extra or {}

    def to_detail(self) -> dict[str, Any]:
        """Serialize into the standard {"code", "message", ...} error detail dict."""
        return {"code": self.code, "message": self.message, **self.extra}


class NotFoundError(AppError):
    """Resource does not exist or is hidden from the caller (HTTP 404)."""

    def __init__(
        self,
        *,
        code: str = "NOT_FOUND",
        message: str = "Resource not found",
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=404, code=code, message=message, extra=extra)


class ConflictError(AppError):
    """Operation conflicts with current resource state (HTTP 409)."""

    def __init__(
        self,
        *,
        code: str = "CONFLICT",
        message: str = "Resource conflict",
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=409, code=code, message=message, extra=extra)


class DomainValidationError(AppError):
    """Domain-level validation failure (HTTP 422)."""

    def __init__(
        self,
        *,
        code: str = "VALIDATION_ERROR",
        message: str = "Validation failed",
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(status_code=422, code=code, message=message, extra=extra)


from __future__ import annotations

from packages.contracts import ContractError, ErrorCode

from .catalog import ERROR_CATALOG
from .types import ErrorSeverity, UserFacingError


def _contract_error_to_user_error(exc: ContractError) -> UserFacingError:
    descriptor = ERROR_CATALOG.get(
        exc.code,
        ERROR_CATALOG[ErrorCode.INTERNAL_ERROR],
    )
    retriable = exc.retriable if isinstance(exc.retriable, bool) else descriptor.default_retriable
    details = dict(exc.details)
    user_message = descriptor.user_message
    hint = details.get("hint")
    if isinstance(hint, str) and hint.strip():
        user_message = f"{user_message} {hint.strip()}"
    return UserFacingError(
        code=descriptor.code,
        http_status=descriptor.http_status,
        severity=descriptor.severity,
        user_message=user_message,
        developer_message=str(exc),
        retriable=retriable,
        details=details,
    )


def map_exception_to_user_error(exc: Exception) -> UserFacingError:
    if isinstance(exc, ContractError):
        return _contract_error_to_user_error(exc)

    if isinstance(exc, ValueError):
        descriptor = ERROR_CATALOG[ErrorCode.VALIDATION_FAILED]
        return UserFacingError(
            code=descriptor.code,
            http_status=descriptor.http_status,
            severity=descriptor.severity,
            user_message=descriptor.user_message,
            developer_message=str(exc),
            retriable=descriptor.default_retriable,
            details={},
        )

    descriptor = ERROR_CATALOG[ErrorCode.INTERNAL_ERROR]
    return UserFacingError(
        code=descriptor.code,
        http_status=descriptor.http_status,
        severity=descriptor.severity,
        user_message=descriptor.user_message,
        developer_message=str(exc),
        retriable=descriptor.default_retriable,
        details={},
    )


__all__ = ["ErrorSeverity", "UserFacingError", "map_exception_to_user_error"]

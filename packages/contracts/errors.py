from __future__ import annotations

from enum import Enum
from typing import Any, Mapping


class ErrorCode(str, Enum):
    AUDIO_DEVICE_UNAVAILABLE = "audio_device_unavailable"
    NETWORK_UNAVAILABLE = "network_unavailable"
    AUTH_INVALID = "auth_invalid"
    PROVIDER_NOT_SUPPORTED = "provider_not_supported"
    MODEL_NOT_FOUND = "model_not_found"
    VALIDATION_FAILED = "validation_failed"
    EXPORT_FAILED = "export_failed"
    INTERNAL_ERROR = "internal_error"


class ContractError(RuntimeError):
    """Typed error shared by contracts and adapters."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        retriable: bool = False,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retriable = retriable
        self.details = dict(details or {})

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": str(self),
            "retriable": self.retriable,
            "details": self.details,
        }


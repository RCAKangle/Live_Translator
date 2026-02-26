from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from packages.contracts import ErrorCode


class ErrorSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class UserFacingError:
    code: ErrorCode
    http_status: int
    severity: ErrorSeverity
    user_message: str
    developer_message: str
    retriable: bool
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "http_status": self.http_status,
            "severity": self.severity.value,
            "user_message": self.user_message,
            "developer_message": self.developer_message,
            "retriable": self.retriable,
            "details": self.details,
        }


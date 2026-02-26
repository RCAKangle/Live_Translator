from __future__ import annotations

from dataclasses import dataclass

from packages.contracts import ContractError, ErrorCode, TranslationEngine, TranslationRequest, TranslationResult
from services.backend.errors import UserFacingError, map_exception_to_user_error


@dataclass(slots=True)
class TranslationExecutionOutcome:
    result: TranslationResult
    degraded: bool
    user_error: UserFacingError | None


class ResilientTranslationRunner:
    def __init__(self, *, translation_engine: TranslationEngine) -> None:
        self._translation_engine = translation_engine
        self._last_error: UserFacingError | None = None

    @property
    def last_error(self) -> UserFacingError | None:
        return self._last_error

    def translate(self, request: TranslationRequest) -> TranslationExecutionOutcome:
        try:
            result = self._translation_engine.translate(request)
        except ContractError as exc:
            if exc.code in (ErrorCode.AUTH_INVALID, ErrorCode.NETWORK_UNAVAILABLE):
                mapped = map_exception_to_user_error(exc)
                self._last_error = mapped
                fallback = TranslationResult(
                    session_id=request.session_id,
                    segment_id=request.segment_id,
                    translated_text=request.source_text,
                    target_language=request.target_language,
                    metadata={
                        "degraded": True,
                        "fallback": "source_only",
                        "error_code": mapped.code.value,
                    },
                )
                return TranslationExecutionOutcome(
                    result=fallback,
                    degraded=True,
                    user_error=mapped,
                )
            raise

        self._last_error = None
        return TranslationExecutionOutcome(
            result=result,
            degraded=False,
            user_error=None,
        )


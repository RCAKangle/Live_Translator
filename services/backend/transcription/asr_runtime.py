from __future__ import annotations

from dataclasses import dataclass

from packages.contracts import AsrEngine, AudioFrame, ContractError, ErrorCode, TranscriptSegment
from services.backend.errors import UserFacingError, map_exception_to_user_error


@dataclass(slots=True)
class AsrTranscriptionOutcome:
    segments: list[TranscriptSegment]
    degraded: bool
    user_error: UserFacingError | None


class ResilientAsrRunner:
    def __init__(self, *, asr_engine: AsrEngine) -> None:
        self._asr_engine = asr_engine
        self._last_error: UserFacingError | None = None

    @property
    def last_error(self) -> UserFacingError | None:
        return self._last_error

    def transcribe(self, frame: AudioFrame) -> AsrTranscriptionOutcome:
        try:
            result = self._asr_engine.transcribe(frame)
        except ContractError as exc:
            if exc.code in (ErrorCode.AUTH_INVALID, ErrorCode.NETWORK_UNAVAILABLE):
                mapped = map_exception_to_user_error(exc)
                self._last_error = mapped
                return AsrTranscriptionOutcome(
                    segments=[],
                    degraded=True,
                    user_error=mapped,
                )
            raise

        segments = list(result)
        self._last_error = None
        return AsrTranscriptionOutcome(
            segments=segments,
            degraded=False,
            user_error=None,
        )

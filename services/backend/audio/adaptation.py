from __future__ import annotations

import audioop
from dataclasses import dataclass, field

from packages.contracts import AudioFrame, ContractError, ErrorCode


SUPPORTED_TARGET_SAMPLE_RATES = {16000, 44100, 48000}
SUPPORTED_CHANNELS = {1, 2}


def _validation_error(message: str) -> ContractError:
    return ContractError(
        ErrorCode.VALIDATION_FAILED,
        message,
        retriable=False,
        details={},
    )


@dataclass(slots=True)
class AudioFormatAdapter:
    source_sample_rate: int
    source_channels: int
    target_sample_rate: int
    target_channels: int
    sample_width: int = 2
    _ratecv_state: tuple | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        if self.source_sample_rate <= 0:
            raise _validation_error("source_sample_rate must be > 0")
        if self.source_channels not in SUPPORTED_CHANNELS:
            raise _validation_error("source_channels must be 1 or 2")
        if self.target_sample_rate not in SUPPORTED_TARGET_SAMPLE_RATES:
            raise _validation_error(
                "target_sample_rate must be one of 16000/44100/48000"
            )
        if self.target_channels not in SUPPORTED_CHANNELS:
            raise _validation_error("target_channels must be 1 or 2")
        if self.sample_width != 2:
            raise _validation_error("sample_width must be 2 for PCM16")

    def adapt_pcm(self, pcm_bytes: bytes) -> bytes:
        if not pcm_bytes:
            return b""

        converted = pcm_bytes
        try:
            if self.source_channels == 2 and self.target_channels == 1:
                converted = audioop.tomono(converted, self.sample_width, 0.5, 0.5)
            elif self.source_channels == 1 and self.target_channels == 2:
                converted = audioop.tostereo(converted, self.sample_width, 1.0, 1.0)

            if self.source_sample_rate != self.target_sample_rate:
                converted, self._ratecv_state = audioop.ratecv(
                    converted,
                    self.sample_width,
                    self.target_channels,
                    self.source_sample_rate,
                    self.target_sample_rate,
                    self._ratecv_state,
                )
        except Exception as exc:
            raise ContractError(
                ErrorCode.AUDIO_DEVICE_UNAVAILABLE,
                "Audio format adaptation failed",
                retriable=True,
                details={"reason": str(exc)},
            ) from exc
        return converted


def adapt_audio_frame(
    frame: AudioFrame, *, target_sample_rate: int, target_channels: int
) -> AudioFrame:
    adapter = AudioFormatAdapter(
        source_sample_rate=frame.sample_rate,
        source_channels=frame.channels,
        target_sample_rate=target_sample_rate,
        target_channels=target_channels,
    )
    converted_pcm = adapter.adapt_pcm(frame.pcm_bytes)
    return AudioFrame(
        session_id=frame.session_id,
        sequence_id=frame.sequence_id,
        timestamp_ms=frame.timestamp_ms,
        sample_rate=target_sample_rate,
        channels=target_channels,
        pcm_bytes=converted_pcm,
    )


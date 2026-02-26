from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Mapping, Protocol, Sequence, runtime_checkable

from packages.contracts import (
    AudioFrame,
    ContractError,
    ErrorCode,
    SegmentState,
    TranscriptSegment,
)
from services.backend.config.schema import ProviderConfig, ProviderKind
from services.backend.network import classify_failure_type, compute_retry_delay_seconds


@runtime_checkable
class StreamingAsrTransport(Protocol):
    def stream_transcribe(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Sequence[Mapping[str, object]]:
        """Send one streaming ASR request and return normalized stream events."""


@dataclass(slots=True)
class UrllibStreamingAsrTransport:
    def stream_transcribe(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Sequence[Mapping[str, object]]:
        request = urllib.request.Request(
            url=endpoint,
            data=json.dumps(dict(payload), ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise ContractError(
                    ErrorCode.AUTH_INVALID,
                    "ASR API authentication failed",
                    retriable=False,
                ) from exc
            if exc.code == 429:
                raise ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "ASR API rate limit reached",
                    retriable=True,
                    details={
                        "http_status": exc.code,
                        "failure_type": "rate_limit",
                        "hint": "ASR rate limit reached. Retry later or reduce request frequency.",
                    },
                ) from exc
            if exc.code in (408, 500, 502, 503, 504):
                raise OSError(f"asr_upstream_http_{exc.code}") from exc
            raise ContractError(
                ErrorCode.NETWORK_UNAVAILABLE,
                f"ASR API request failed with status {exc.code}",
                retriable=True,
                details={"http_status": exc.code},
            ) from exc
        except urllib.error.URLError as exc:
            raise OSError(f"asr_transport_error: {exc.reason}") from exc

        try:
            payload_obj = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "ASR API returned invalid JSON",
                retriable=False,
            ) from exc
        if not isinstance(payload_obj, dict):
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "ASR API response must be a JSON object",
                retriable=False,
            )
        events = payload_obj.get("segments", [])
        if not isinstance(events, list):
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "ASR API response field 'segments' must be a list",
                retriable=False,
            )
        normalized: list[Mapping[str, object]] = []
        for event in events:
            if not isinstance(event, dict):
                raise ContractError(
                    ErrorCode.VALIDATION_FAILED,
                    "ASR API stream event must be an object",
                    retriable=False,
                )
            normalized.append(event)
        return normalized


@runtime_checkable
class AsrAdapter(Protocol):
    provider_name: str
    model: str

    def transcribe(self, frame: AudioFrame) -> Sequence[TranscriptSegment]:
        """Transcribe one audio frame with provider-specific adapter."""


@dataclass(slots=True)
class OpenAICompatibleAsrAdapter:
    model: str
    base_url: str
    api_key: str | None
    timeout_seconds: float
    retry_attempts: int = 2
    retry_base_delay_seconds: float = 0.2
    retry_max_delay_seconds: float = 2.0
    sleep_fn: Callable[[float], None] = time.sleep
    transport: StreamingAsrTransport | None = None
    source_language: str = "auto"
    auto_detect_source: bool = True
    provider_name: str = "openai_compatible"

    def __post_init__(self) -> None:
        if self.transport is None:
            self.transport = UrllibStreamingAsrTransport()
        self._apply_source_language_config(
            source_language=self.source_language,
            auto_detect_source=self.auto_detect_source,
        )

    def set_source_language(self, *, source_language: str, auto_detect_source: bool) -> None:
        self._apply_source_language_config(
            source_language=source_language,
            auto_detect_source=auto_detect_source,
        )

    def transcribe(self, frame: AudioFrame) -> Sequence[TranscriptSegment]:
        if not self.api_key:
            raise ContractError(
                ErrorCode.AUTH_INVALID,
                "API key is required for OpenAI-compatible ASR provider",
                retriable=False,
            )
        events = self._request_stream_events(frame=frame)
        return self._map_stream_events(frame=frame, events=events)

    def _request_stream_events(self, *, frame: AudioFrame) -> Sequence[Mapping[str, object]]:
        endpoint = f"{self.base_url.rstrip('/')}/audio/transcriptions/stream"
        payload = {
            "model": self.model,
            "stream": True,
            "audio_base64": base64.b64encode(frame.pcm_bytes).decode("ascii"),
            "sample_rate": frame.sample_rate,
            "channels": frame.channels,
            "session_id": frame.session_id,
            "sequence_id": frame.sequence_id,
            "timestamp_ms": frame.timestamp_ms,
        }
        if not self.auto_detect_source:
            payload["language"] = self.source_language
        attempts_limit = self.retry_attempts + 1
        retry_delays_ms: list[int] = []
        assert self.transport is not None
        for attempt in range(1, attempts_limit + 1):
            try:
                return self.transport.stream_transcribe(
                    endpoint=endpoint,
                    api_key=self.api_key,
                    timeout_seconds=self.timeout_seconds,
                    payload=payload,
                )
            except ContractError as exc:
                if exc.code == ErrorCode.AUTH_INVALID:
                    raise
                if exc.code == ErrorCode.NETWORK_UNAVAILABLE:
                    normalized = self._normalize_network_error(exc)
                    if attempt < attempts_limit and normalized.retriable:
                        retry_delays_ms.append(
                            self._sleep_before_retry(
                                attempt=attempt,
                                failure_type=str(normalized.details.get("failure_type") or "network"),
                            )
                        )
                        continue
                    raise normalized
                raise
            except TimeoutError as exc:
                if attempt < attempts_limit:
                    retry_delays_ms.append(
                        self._sleep_before_retry(attempt=attempt, failure_type="network")
                    )
                    continue
                raise ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "ASR API request timed out",
                    retriable=True,
                    details={
                        "attempts": attempt,
                        "timeout_seconds": self.timeout_seconds,
                        "failure_type": "network",
                        "hint": "ASR network timeout. Check connectivity and retry.",
                        "retry_delays_ms": retry_delays_ms,
                    },
                ) from exc
            except OSError as exc:
                failure_type = classify_failure_type(str(exc))
                if attempt < attempts_limit:
                    retry_delays_ms.append(
                        self._sleep_before_retry(attempt=attempt, failure_type=failure_type)
                    )
                    continue
                raise self._map_oserror_to_network_failure(
                    exc=exc,
                    attempts=attempt,
                    retry_delays_ms=retry_delays_ms,
                ) from exc
        raise ContractError(
            ErrorCode.NETWORK_UNAVAILABLE,
            "ASR API request failed",
            retriable=True,
        )

    def _map_stream_events(
        self,
        *,
        frame: AudioFrame,
        events: Sequence[Mapping[str, object]],
    ) -> Sequence[TranscriptSegment]:
        segments: list[TranscriptSegment] = []
        for index, event in enumerate(events):
            state_raw = str(event.get("state", SegmentState.FINAL.value))
            try:
                state = SegmentState(state_raw)
            except ValueError as exc:
                raise ContractError(
                    ErrorCode.VALIDATION_FAILED,
                    f"Unsupported ASR segment state: {state_raw}",
                    retriable=False,
                ) from exc
            text = str(event.get("text", "")).strip()
            if not text:
                continue
            started_at_ms = int(event.get("started_at_ms", frame.timestamp_ms))
            ended_at_ms = int(event.get("ended_at_ms", started_at_ms))
            if ended_at_ms < started_at_ms:
                ended_at_ms = started_at_ms
            segments.append(
                TranscriptSegment(
                    session_id=frame.session_id,
                    segment_id=str(event.get("segment_id", f"{frame.sequence_id}-{index + 1}")),
                    state=state,
                    source_language=self._resolve_source_language(event=event),
                    text=text,
                    started_at_ms=started_at_ms,
                    ended_at_ms=ended_at_ms,
                )
            )
        return segments

    def _apply_source_language_config(self, *, source_language: str, auto_detect_source: bool) -> None:
        normalized = source_language.strip()
        if not normalized:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "source_language must not be empty",
                retriable=False,
            )
        if auto_detect_source and normalized != "auto":
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "source_language must be 'auto' when auto_detect_source=true",
                retriable=False,
            )
        if not auto_detect_source and normalized == "auto":
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "source_language must be explicit when auto_detect_source=false",
                retriable=False,
            )
        self.source_language = normalized
        self.auto_detect_source = auto_detect_source

    def _resolve_source_language(self, *, event: Mapping[str, object]) -> str:
        if not self.auto_detect_source:
            return self.source_language
        detected = str(event.get("source_language", "")).strip()
        return detected or "auto"

    def _normalize_network_error(self, exc: ContractError) -> ContractError:
        details = dict(exc.details)
        if details.get("failure_type"):
            return exc
        details["failure_type"] = "network"
        details["hint"] = details.get("hint") or "ASR network issue detected. Please retry."
        return ContractError(
            ErrorCode.NETWORK_UNAVAILABLE,
            str(exc),
            retriable=exc.retriable,
            details=details,
        )

    def _map_oserror_to_network_failure(
        self,
        *,
        exc: OSError,
        attempts: int,
        retry_delays_ms: list[int] | None = None,
    ) -> ContractError:
        reason = str(exc)
        failure_type = classify_failure_type(reason)
        if failure_type == "rate_limit":
            return ContractError(
                ErrorCode.NETWORK_UNAVAILABLE,
                "ASR API rate limit reached",
                retriable=True,
                details={
                    "attempts": attempts,
                    "reason": reason,
                    "failure_type": "rate_limit",
                    "hint": "ASR rate limit reached. Retry later or reduce request frequency.",
                    "retry_delays_ms": list(retry_delays_ms or []),
                },
            )
        hint = "ASR network issue detected. Check connectivity and retry."
        if failure_type == "disconnect":
            hint = "ASR service disconnected. Check network connection and endpoint."
        return ContractError(
            ErrorCode.NETWORK_UNAVAILABLE,
            "ASR API request failed",
            retriable=True,
            details={
                "attempts": attempts,
                "reason": reason,
                "failure_type": failure_type,
                "hint": hint,
                "retry_delays_ms": list(retry_delays_ms or []),
            },
        )

    def _sleep_before_retry(self, *, attempt: int, failure_type: str) -> int:
        delay_seconds = compute_retry_delay_seconds(
            attempt=attempt,
            failure_type=failure_type,
            base_delay_seconds=self.retry_base_delay_seconds,
            max_delay_seconds=self.retry_max_delay_seconds,
        )
        if delay_seconds > 0:
            self.sleep_fn(delay_seconds)
        return int(delay_seconds * 1000)


@dataclass(slots=True)
class OllamaAsrAdapter:
    model: str
    base_url: str
    provider_name: str = "ollama"

    def transcribe(self, frame: AudioFrame) -> Sequence[TranscriptSegment]:
        return [
            TranscriptSegment(
                session_id=frame.session_id,
                segment_id=f"{frame.sequence_id}-1",
                state=SegmentState.FINAL,
                source_language="auto",
                text=f"[ollama-asr:{self.model}] frame-{frame.sequence_id}",
                started_at_ms=frame.timestamp_ms,
                ended_at_ms=frame.timestamp_ms,
            )
        ]


def build_asr_adapter(
    provider: ProviderConfig,
    *,
    transport: StreamingAsrTransport | None = None,
    source_language: str = "auto",
    auto_detect_source: bool = True,
) -> AsrAdapter:
    if provider.kind == ProviderKind.OPENAI_COMPATIBLE:
        return OpenAICompatibleAsrAdapter(
            model=provider.model,
            base_url=provider.base_url,
            api_key=provider.api_key,
            timeout_seconds=provider.timeout_seconds,
            retry_attempts=provider.retry_attempts,
            transport=transport,
            source_language=source_language,
            auto_detect_source=auto_detect_source,
        )
    if provider.kind == ProviderKind.OLLAMA:
        return OllamaAsrAdapter(
            model=provider.model,
            base_url=provider.base_url,
        )
    raise ContractError(
        ErrorCode.PROVIDER_NOT_SUPPORTED,
        f"Unsupported provider: {provider.kind}",
        retriable=False,
    )

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Mapping, Protocol, runtime_checkable

from packages.contracts import ContractError, ErrorCode, TranslationRequest, TranslationResult
from services.backend.config.schema import ProviderConfig, ProviderKind
from services.backend.network import classify_failure_type, compute_retry_delay_seconds


@runtime_checkable
class TranslationTransport(Protocol):
    def translate(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        """Send one translation request and return normalized response payload."""


@runtime_checkable
class OllamaTranslationTransport(Protocol):
    def generate(
        self,
        *,
        endpoint: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        """Send one local Ollama generate request and return normalized payload."""


@dataclass(slots=True)
class UrllibTranslationTransport:
    def translate(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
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
                    "Translation API authentication failed",
                    retriable=False,
                ) from exc
            if exc.code == 429:
                raise ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "Translation API rate limit reached",
                    retriable=True,
                    details={
                        "http_status": exc.code,
                        "failure_type": "rate_limit",
                        "hint": "Translation rate limit reached. Retry later or reduce request frequency.",
                    },
                ) from exc
            if exc.code in (408, 500, 502, 503, 504):
                raise OSError(f"translation_upstream_http_{exc.code}") from exc
            raise ContractError(
                ErrorCode.NETWORK_UNAVAILABLE,
                f"Translation API request failed with status {exc.code}",
                retriable=True,
                details={"http_status": exc.code},
            ) from exc
        except urllib.error.URLError as exc:
            raise OSError(f"translation_transport_error: {exc.reason}") from exc

        try:
            payload_obj = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "Translation API returned invalid JSON",
                retriable=False,
            ) from exc
        if not isinstance(payload_obj, dict):
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "Translation API response must be a JSON object",
                retriable=False,
            )
        return payload_obj


@dataclass(slots=True)
class UrllibOllamaTranslationTransport:
    def generate(
        self,
        *,
        endpoint: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        request = urllib.request.Request(
            url=endpoint,
            data=json.dumps(dict(payload), ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code in (408, 429, 500, 502, 503, 504):
                raise OSError(f"ollama_upstream_http_{exc.code}") from exc
            raise ContractError(
                ErrorCode.NETWORK_UNAVAILABLE,
                f"Ollama request failed with status {exc.code}",
                retriable=True,
                details={"http_status": exc.code, "failure_type": "network"},
            ) from exc
        except urllib.error.URLError as exc:
            raise OSError(f"ollama_transport_error: {exc.reason}") from exc

        try:
            payload_obj = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "Ollama response returned invalid JSON",
                retriable=False,
            ) from exc
        if not isinstance(payload_obj, dict):
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "Ollama response must be a JSON object",
                retriable=False,
            )
        return payload_obj


@runtime_checkable
class TranslationAdapter(Protocol):
    provider_name: str
    model: str

    def translate(self, request: TranslationRequest) -> TranslationResult:
        """Translate one request with a provider-specific adapter."""


@dataclass(slots=True)
class OpenAICompatibleTranslationAdapter:
    model: str
    base_url: str
    api_key: str | None
    timeout_seconds: float
    retry_attempts: int = 2
    retry_base_delay_seconds: float = 0.2
    retry_max_delay_seconds: float = 2.0
    sleep_fn: Callable[[float], None] = time.sleep
    transport: TranslationTransport | None = None
    provider_name: str = "openai_compatible"

    def __post_init__(self) -> None:
        if self.transport is None:
            self.transport = UrllibTranslationTransport()

    def translate(self, request: TranslationRequest) -> TranslationResult:
        if not self.api_key:
            raise ContractError(
                ErrorCode.AUTH_INVALID,
                "API key is required for OpenAI-compatible provider",
                retriable=False,
            )
        payload = self._request_translation_payload(request=request)
        translated = self._resolve_translated_text(payload=payload)
        return TranslationResult(
            session_id=request.session_id,
            segment_id=request.segment_id,
            translated_text=translated,
            target_language=request.target_language,
            metadata={
                "provider": self.provider_name,
                "base_url": self.base_url,
                "model": self.model,
            },
        )

    def _request_translation_payload(self, *, request: TranslationRequest) -> Mapping[str, object]:
        endpoint = f"{self.base_url.rstrip('/')}/translations"
        payload = {
            "model": self.model,
            "source_text": request.source_text,
            "source_language": request.source_language,
            "target_language": request.target_language,
            "context_window": list(request.context_window),
            "session_id": request.session_id,
            "segment_id": request.segment_id,
        }
        attempts_limit = self.retry_attempts + 1
        retry_delays_ms: list[int] = []
        assert self.transport is not None
        for attempt in range(1, attempts_limit + 1):
            try:
                return self.transport.translate(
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
                    "Translation API request timed out",
                    retriable=True,
                    details={
                        "attempts": attempt,
                        "timeout_seconds": self.timeout_seconds,
                        "failure_type": "network",
                        "hint": "Translation network timeout. Check connectivity and retry.",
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
                hint = "Translation network issue detected. Check connectivity and retry."
                if failure_type == "disconnect":
                    hint = "Translation service disconnected. Check network connection and endpoint."
                if failure_type == "rate_limit":
                    hint = "Translation rate limit reached. Retry later or reduce request frequency."
                raise ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "Translation API request failed",
                    retriable=True,
                    details={
                        "attempts": attempt,
                        "reason": str(exc),
                        "failure_type": failure_type,
                        "hint": hint,
                        "retry_delays_ms": retry_delays_ms,
                    },
                ) from exc
        raise ContractError(
            ErrorCode.NETWORK_UNAVAILABLE,
            "Translation API request failed",
            retriable=True,
        )

    def _resolve_translated_text(self, *, payload: Mapping[str, object]) -> str:
        translated = payload.get("translated_text")
        if isinstance(translated, str):
            normalized = translated.strip()
            if normalized:
                return normalized
        raise ContractError(
            ErrorCode.VALIDATION_FAILED,
            "Translation API response missing field 'translated_text'",
            retriable=False,
        )

    def _normalize_network_error(self, exc: ContractError) -> ContractError:
        details = dict(exc.details)
        if details.get("failure_type"):
            return exc
        details["failure_type"] = "network"
        details["hint"] = details.get("hint") or "Translation network issue detected. Please retry."
        return ContractError(
            ErrorCode.NETWORK_UNAVAILABLE,
            str(exc),
            retriable=exc.retriable,
            details=details,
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
class OllamaTranslationAdapter:
    model: str
    base_url: str
    timeout_seconds: float
    retry_attempts: int = 2
    retry_base_delay_seconds: float = 0.2
    retry_max_delay_seconds: float = 2.0
    sleep_fn: Callable[[float], None] = time.sleep
    transport: OllamaTranslationTransport | None = None
    provider_name: str = "ollama"

    def __post_init__(self) -> None:
        if self.transport is None:
            self.transport = UrllibOllamaTranslationTransport()

    def translate(self, request: TranslationRequest) -> TranslationResult:
        endpoint = f"{self.base_url.rstrip('/')}/api/generate"
        prompt = self._build_prompt(request=request)
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        attempts_limit = self.retry_attempts + 1
        retry_delays_ms: list[int] = []
        assert self.transport is not None
        for attempt in range(1, attempts_limit + 1):
            try:
                response_payload = self.transport.generate(
                    endpoint=endpoint,
                    timeout_seconds=self.timeout_seconds,
                    payload=payload,
                )
                translated = self._resolve_translated_text(payload=response_payload)
                break
            except ContractError as exc:
                if exc.code == ErrorCode.NETWORK_UNAVAILABLE and attempt < attempts_limit and exc.retriable:
                    retry_delays_ms.append(
                        self._sleep_before_retry(
                            attempt=attempt,
                            failure_type=str(exc.details.get("failure_type") or "network"),
                        )
                    )
                    continue
                raise
            except TimeoutError as exc:
                if attempt < attempts_limit:
                    retry_delays_ms.append(
                        self._sleep_before_retry(attempt=attempt, failure_type="network")
                    )
                    continue
                raise ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "Ollama request timed out",
                    retriable=True,
                    details={
                        "attempts": attempt,
                        "timeout_seconds": self.timeout_seconds,
                        "failure_type": "network",
                        "hint": "Ollama request timed out. Check local runtime status.",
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
                hint = "Ollama is unavailable. Ensure local service is running."
                if failure_type == "disconnect":
                    hint = "Ollama disconnected. Ensure local runtime is running and reachable."
                raise ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "Ollama request failed",
                    retriable=True,
                    details={
                        "attempts": attempt,
                        "reason": str(exc),
                        "failure_type": failure_type,
                        "hint": hint,
                        "retry_delays_ms": retry_delays_ms,
                    },
                ) from exc
        return TranslationResult(
            session_id=request.session_id,
            segment_id=request.segment_id,
            translated_text=translated,
            target_language=request.target_language,
            metadata={
                "provider": self.provider_name,
                "base_url": self.base_url,
                "model": self.model,
                "mode": "ollama_generate",
            },
        )

    def _build_prompt(self, *, request: TranslationRequest) -> str:
        context_lines = [item.strip() for item in request.context_window if item.strip()]
        context_block = "\n".join(f"- {line}" for line in context_lines[-5:])
        prompt_parts = [
            f"Translate text from {request.source_language} to {request.target_language}.",
            "Return only the translated text without explanations.",
        ]
        if context_block:
            prompt_parts.append("Context:\n" + context_block)
        prompt_parts.append("Text:\n" + request.source_text)
        return "\n\n".join(prompt_parts)

    def _resolve_translated_text(self, *, payload: Mapping[str, object]) -> str:
        response_text = payload.get("response")
        if isinstance(response_text, str) and response_text.strip():
            return response_text.strip()
        message_obj = payload.get("message")
        if isinstance(message_obj, dict):
            content = message_obj.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
        raise ContractError(
            ErrorCode.VALIDATION_FAILED,
            "Ollama response missing translated content",
            retriable=False,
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


def build_translation_adapter(
    provider: ProviderConfig,
    *,
    transport: TranslationTransport | None = None,
    ollama_transport: OllamaTranslationTransport | None = None,
) -> TranslationAdapter:
    if provider.kind == ProviderKind.OPENAI_COMPATIBLE:
        return OpenAICompatibleTranslationAdapter(
            model=provider.model,
            base_url=provider.base_url,
            api_key=provider.api_key,
            timeout_seconds=provider.timeout_seconds,
            retry_attempts=provider.retry_attempts,
            transport=transport,
        )
    if provider.kind == ProviderKind.OLLAMA:
        return OllamaTranslationAdapter(
            model=provider.model,
            base_url=provider.base_url,
            timeout_seconds=provider.timeout_seconds,
            retry_attempts=provider.retry_attempts,
            transport=ollama_transport,
        )
    raise ContractError(
        ErrorCode.PROVIDER_NOT_SUPPORTED,
        f"Unsupported provider: {provider.kind}",
        retriable=False,
    )

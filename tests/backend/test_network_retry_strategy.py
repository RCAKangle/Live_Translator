from __future__ import annotations

import unittest
from typing import Mapping, Sequence

from packages.contracts import AudioFrame, ContractError, ErrorCode, TranslationRequest
from services.backend.adapters.asr import OpenAICompatibleAsrAdapter
from services.backend.adapters.translation import (
    OllamaTranslationAdapter,
    OpenAICompatibleTranslationAdapter,
)
from services.backend.network.retry import classify_failure_type, compute_retry_delay_seconds


class SleepRecorder:
    def __init__(self) -> None:
        self.calls: list[float] = []

    def sleep(self, delay: float) -> None:
        self.calls.append(delay)


class ScriptedAsrTransport:
    def __init__(self, outcomes: Sequence[object]) -> None:
        self._outcomes = list(outcomes)
        self.calls = 0

    def stream_transcribe(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Sequence[Mapping[str, object]]:
        _ = (endpoint, api_key, timeout_seconds, payload)
        self.calls += 1
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class ScriptedTranslationTransport:
    def __init__(self, actions: Sequence[object]) -> None:
        self._actions = list(actions)
        self.calls = 0

    def translate(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        _ = (endpoint, api_key, timeout_seconds, payload)
        self.calls += 1
        action = self._actions.pop(0)
        if isinstance(action, Exception):
            raise action
        return action


class ScriptedOllamaTransport:
    def __init__(self, actions: Sequence[object]) -> None:
        self._actions = list(actions)
        self.calls = 0

    def generate(
        self,
        *,
        endpoint: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        _ = (endpoint, timeout_seconds, payload)
        self.calls += 1
        action = self._actions.pop(0)
        if isinstance(action, Exception):
            raise action
        return action


def _frame() -> AudioFrame:
    return AudioFrame(
        session_id="s-1",
        sequence_id=1,
        timestamp_ms=1000,
        sample_rate=16000,
        channels=1,
        pcm_bytes=b"\x01\x02",
    )


def _request() -> TranslationRequest:
    return TranslationRequest(
        session_id="s-1",
        segment_id="seg-1",
        source_text="hello",
        source_language="en",
        target_language="zh-CN",
        context_window=[],
    )


class NetworkRetryStrategyTests(unittest.TestCase):
    def test_classify_failure_type_recognizes_disconnect(self) -> None:
        self.assertEqual(
            classify_failure_type("translation_transport_error: [WinError 10061] connection refused"),
            "disconnect",
        )
        self.assertEqual(classify_failure_type("asr_upstream_http_429"), "rate_limit")
        self.assertEqual(classify_failure_type("temporary network jitter"), "network")

    def test_compute_retry_delay_uses_exponential_backoff(self) -> None:
        first = compute_retry_delay_seconds(
            attempt=1,
            failure_type="network",
            base_delay_seconds=0.2,
            max_delay_seconds=2.0,
        )
        second = compute_retry_delay_seconds(
            attempt=2,
            failure_type="network",
            base_delay_seconds=0.2,
            max_delay_seconds=2.0,
        )
        self.assertGreater(second, first)
        self.assertEqual(first, 0.2)
        self.assertEqual(second, 0.4)

    def test_asr_disconnect_exhaustion_maps_failure_type_and_records_delays(self) -> None:
        sleeper = SleepRecorder()
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=2.0,
            retry_attempts=1,
            transport=ScriptedAsrTransport(
                [OSError("asr_transport_error: connection refused"), OSError("asr_transport_error: connection refused")]
            ),
            sleep_fn=sleeper.sleep,
        )
        with self.assertRaises(ContractError) as context:
            adapter.transcribe(_frame())
        self.assertEqual(context.exception.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertEqual(context.exception.details.get("failure_type"), "disconnect")
        self.assertEqual(context.exception.details.get("attempts"), 2)
        self.assertEqual(context.exception.details.get("retry_delays_ms"), [300])
        self.assertEqual(len(sleeper.calls), 1)
        self.assertAlmostEqual(sleeper.calls[0], 0.3, places=2)

    def test_translation_rate_limit_retry_uses_backoff_then_succeeds(self) -> None:
        sleeper = SleepRecorder()
        transport = ScriptedTranslationTransport(
            [
                ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "rate limit",
                    retriable=True,
                    details={"failure_type": "rate_limit", "hint": "rate limit"},
                ),
                {"translated_text": "你好"},
            ]
        )
        adapter = OpenAICompatibleTranslationAdapter(
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=2.0,
            retry_attempts=1,
            transport=transport,
            sleep_fn=sleeper.sleep,
        )
        result = adapter.translate(_request())
        self.assertEqual(result.translated_text, "你好")
        self.assertEqual(transport.calls, 2)
        self.assertEqual(len(sleeper.calls), 1)
        self.assertGreaterEqual(sleeper.calls[0], 0.49)

    def test_ollama_disconnect_exhaustion_maps_disconnect_failure_type(self) -> None:
        sleeper = SleepRecorder()
        adapter = OllamaTranslationAdapter(
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            timeout_seconds=2.0,
            retry_attempts=1,
            transport=ScriptedOllamaTransport(
                [
                    OSError("ollama_transport_error: connection refused"),
                    OSError("ollama_transport_error: connection refused"),
                ]
            ),
            sleep_fn=sleeper.sleep,
        )
        with self.assertRaises(ContractError) as context:
            adapter.translate(_request())
        self.assertEqual(context.exception.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertEqual(context.exception.details.get("failure_type"), "disconnect")
        self.assertEqual(context.exception.details.get("retry_delays_ms"), [300])
        self.assertEqual(len(sleeper.calls), 1)


if __name__ == "__main__":
    unittest.main()

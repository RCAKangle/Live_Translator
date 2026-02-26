import unittest

from packages.contracts import AudioFrame, ContractError, ErrorCode, SegmentState
from services.backend.adapters.asr import OpenAICompatibleAsrAdapter


class _FakeStreamingTransport:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = 0
        self.payloads = []

    def stream_transcribe(self, *, endpoint, api_key, timeout_seconds, payload):
        self.calls += 1
        self.payloads.append(dict(payload))
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _build_frame() -> AudioFrame:
    return AudioFrame(
        session_id="s-1",
        sequence_id=7,
        timestamp_ms=12345,
        sample_rate=16000,
        channels=1,
        pcm_bytes=b"\x01\x02\x03\x04",
    )


class AsrStreamingAdapterTests(unittest.TestCase):
    def test_requires_api_key_for_openai_compatible_provider(self) -> None:
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key=None,
            timeout_seconds=5.0,
            retry_attempts=1,
        )

        with self.assertRaises(ContractError) as context:
            adapter.transcribe(_build_frame())

        self.assertEqual(context.exception.code, ErrorCode.AUTH_INVALID)

    def test_retries_timeout_and_returns_streaming_segments(self) -> None:
        transport = _FakeStreamingTransport(
            [
                TimeoutError("timeout #1"),
                [
                    {
                        "segment_id": "seg-1",
                        "state": "partial",
                        "source_language": "en",
                        "text": "hello",
                        "started_at_ms": 12345,
                        "ended_at_ms": 12400,
                    },
                    {
                        "segment_id": "seg-1",
                        "state": "final",
                        "source_language": "en",
                        "text": "hello world",
                        "started_at_ms": 12345,
                        "ended_at_ms": 12600,
                    },
                ],
            ]
        )
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=3.5,
            retry_attempts=1,
            transport=transport,
        )

        segments = adapter.transcribe(_build_frame())

        self.assertEqual(transport.calls, 2)
        self.assertEqual(len(segments), 2)
        self.assertEqual(segments[0].state, SegmentState.PARTIAL)
        self.assertEqual(segments[1].state, SegmentState.FINAL)
        self.assertEqual(segments[1].text, "hello world")

    def test_timeout_exhaustion_maps_to_typed_network_error(self) -> None:
        transport = _FakeStreamingTransport([TimeoutError("timeout #1"), TimeoutError("timeout #2")])
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=1,
            transport=transport,
        )

        with self.assertRaises(ContractError) as context:
            adapter.transcribe(_build_frame())

        self.assertEqual(transport.calls, 2)
        self.assertEqual(context.exception.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertTrue(context.exception.retriable)
        self.assertEqual(context.exception.details.get("attempts"), 2)
        self.assertEqual(context.exception.details.get("failure_type"), "network")

    def test_invalid_state_in_stream_event_raises_validation_error(self) -> None:
        transport = _FakeStreamingTransport(
            [[{"state": "unknown", "text": "x", "source_language": "en"}]]
        )
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=0,
            transport=transport,
        )

        with self.assertRaises(ContractError) as context:
            adapter.transcribe(_build_frame())

        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_auto_detect_uses_detected_language(self) -> None:
        transport = _FakeStreamingTransport(
            [[{"state": "final", "text": "hello", "source_language": "ja"}]]
        )
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=0,
            transport=transport,
            source_language="auto",
            auto_detect_source=True,
        )

        segments = adapter.transcribe(_build_frame())

        self.assertEqual(segments[0].source_language, "ja")
        self.assertNotIn("language", transport.payloads[0])

    def test_manual_source_language_overrides_detected_and_sends_hint(self) -> None:
        transport = _FakeStreamingTransport(
            [[{"state": "final", "text": "hello", "source_language": "ja"}]]
        )
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=0,
            transport=transport,
            source_language="en",
            auto_detect_source=False,
        )

        segments = adapter.transcribe(_build_frame())

        self.assertEqual(segments[0].source_language, "en")
        self.assertEqual(transport.payloads[0].get("language"), "en")

    def test_runtime_switch_source_language(self) -> None:
        transport = _FakeStreamingTransport(
            [[{"state": "final", "text": "bonjour", "source_language": "fr"}]]
        )
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=0,
            transport=transport,
        )
        adapter.set_source_language(source_language="de", auto_detect_source=False)

        segments = adapter.transcribe(_build_frame())

        self.assertEqual(segments[0].source_language, "de")
        self.assertEqual(transport.payloads[0].get("language"), "de")

    def test_manual_mode_rejects_auto_source_language(self) -> None:
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=0,
        )

        with self.assertRaises(ContractError) as context:
            adapter.set_source_language(source_language="auto", auto_detect_source=False)

        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_rate_limit_failure_maps_to_network_with_hint(self) -> None:
        transport = _FakeStreamingTransport([OSError("asr_upstream_http_429")])
        adapter = OpenAICompatibleAsrAdapter(
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key="k-test",
            timeout_seconds=2.0,
            retry_attempts=0,
            transport=transport,
        )

        with self.assertRaises(ContractError) as context:
            adapter.transcribe(_build_frame())

        self.assertEqual(context.exception.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertTrue(context.exception.retriable)
        self.assertEqual(context.exception.details.get("failure_type"), "rate_limit")
        self.assertIn("rate limit", str(context.exception.details.get("hint", "")).lower())


if __name__ == "__main__":
    unittest.main()

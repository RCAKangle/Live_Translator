import unittest

from packages.contracts import AudioFrame, ContractError, ErrorCode, SegmentState, TranscriptSegment
from services.backend.transcription import ResilientAsrRunner


class _FakeAsrEngine:
    def __init__(self, result):
        self._result = result

    def transcribe(self, frame: AudioFrame):
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _frame() -> AudioFrame:
    return AudioFrame(
        session_id="s-1",
        sequence_id=1,
        timestamp_ms=1000,
        sample_rate=16000,
        channels=1,
        pcm_bytes=b"\x00\x01",
    )


class AsrFailureDegradationTests(unittest.TestCase):
    def test_auth_failure_degrades_to_empty_segments_with_user_prompt(self) -> None:
        runner = ResilientAsrRunner(
            asr_engine=_FakeAsrEngine(
                ContractError(ErrorCode.AUTH_INVALID, "bad key", retriable=False)
            )
        )

        outcome = runner.transcribe(_frame())

        self.assertTrue(outcome.degraded)
        self.assertEqual(outcome.segments, [])
        self.assertIsNotNone(outcome.user_error)
        self.assertEqual(outcome.user_error.code, ErrorCode.AUTH_INVALID)
        self.assertFalse(outcome.user_error.retriable)

    def test_rate_limit_failure_degrades_and_keeps_hint(self) -> None:
        runner = ResilientAsrRunner(
            asr_engine=_FakeAsrEngine(
                ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "asr limited",
                    retriable=True,
                    details={"failure_type": "rate_limit", "hint": "ASR rate limit reached"},
                )
            )
        )

        outcome = runner.transcribe(_frame())

        self.assertTrue(outcome.degraded)
        self.assertEqual(outcome.segments, [])
        self.assertIsNotNone(outcome.user_error)
        self.assertEqual(outcome.user_error.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertIn("rate limit", outcome.user_error.user_message.lower())

    def test_unhandled_validation_failure_is_raised(self) -> None:
        runner = ResilientAsrRunner(
            asr_engine=_FakeAsrEngine(
                ContractError(ErrorCode.VALIDATION_FAILED, "invalid payload", retriable=False)
            )
        )

        with self.assertRaises(ContractError) as context:
            runner.transcribe(_frame())

        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_success_path_returns_segments_without_degradation(self) -> None:
        runner = ResilientAsrRunner(
            asr_engine=_FakeAsrEngine(
                [
                    TranscriptSegment(
                        session_id="s-1",
                        segment_id="seg-1",
                        state=SegmentState.FINAL,
                        source_language="en",
                        text="hello",
                        started_at_ms=1000,
                        ended_at_ms=1200,
                    )
                ]
            )
        )

        outcome = runner.transcribe(_frame())

        self.assertFalse(outcome.degraded)
        self.assertEqual(len(outcome.segments), 1)
        self.assertIsNone(outcome.user_error)


if __name__ == "__main__":
    unittest.main()

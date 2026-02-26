import unittest

from packages.contracts import ContractError, ErrorCode, TranslationRequest, TranslationResult
from services.backend.translation import ResilientTranslationRunner


class _FakeTranslationEngine:
    def __init__(self, result):
        self._result = result

    def translate(self, request: TranslationRequest):
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _request() -> TranslationRequest:
    return TranslationRequest(
        session_id="s-1",
        segment_id="seg-1",
        source_text="hello world",
        source_language="en",
        target_language="zh-CN",
        context_window=[],
    )


class TranslationFailureDegradationTests(unittest.TestCase):
    def test_auth_failure_degrades_to_source_text_with_prompt(self) -> None:
        runner = ResilientTranslationRunner(
            translation_engine=_FakeTranslationEngine(
                ContractError(ErrorCode.AUTH_INVALID, "bad key", retriable=False)
            )
        )

        outcome = runner.translate(_request())

        self.assertTrue(outcome.degraded)
        self.assertEqual(outcome.result.translated_text, "hello world")
        self.assertIsNotNone(outcome.user_error)
        self.assertEqual(outcome.user_error.code, ErrorCode.AUTH_INVALID)
        self.assertFalse(outcome.user_error.retriable)
        self.assertEqual(outcome.result.metadata.get("fallback"), "source_only")

    def test_rate_limit_failure_degrades_and_keeps_hint(self) -> None:
        runner = ResilientTranslationRunner(
            translation_engine=_FakeTranslationEngine(
                ContractError(
                    ErrorCode.NETWORK_UNAVAILABLE,
                    "translation limited",
                    retriable=True,
                    details={"failure_type": "rate_limit", "hint": "Translation rate limit reached"},
                )
            )
        )

        outcome = runner.translate(_request())

        self.assertTrue(outcome.degraded)
        self.assertEqual(outcome.result.translated_text, "hello world")
        self.assertIsNotNone(outcome.user_error)
        self.assertEqual(outcome.user_error.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertIn("rate limit", outcome.user_error.user_message.lower())

    def test_unhandled_validation_failure_is_raised(self) -> None:
        runner = ResilientTranslationRunner(
            translation_engine=_FakeTranslationEngine(
                ContractError(ErrorCode.VALIDATION_FAILED, "invalid payload", retriable=False)
            )
        )

        with self.assertRaises(ContractError) as context:
            runner.translate(_request())

        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_success_path_returns_translation_without_degradation(self) -> None:
        runner = ResilientTranslationRunner(
            translation_engine=_FakeTranslationEngine(
                TranslationResult(
                    session_id="s-1",
                    segment_id="seg-1",
                    translated_text="你好，世界",
                    target_language="zh-CN",
                    metadata={"provider": "fake"},
                )
            )
        )

        outcome = runner.translate(_request())

        self.assertFalse(outcome.degraded)
        self.assertEqual(outcome.result.translated_text, "你好，世界")
        self.assertIsNone(outcome.user_error)


if __name__ == "__main__":
    unittest.main()


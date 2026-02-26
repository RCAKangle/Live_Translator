from __future__ import annotations

import unittest
from typing import Mapping

from packages.contracts import ContractError, ErrorCode, TranslationRequest
from services.backend.adapters.translation import OpenAICompatibleTranslationAdapter


class ScriptedTranslationTransport:
    def __init__(self, actions: list[object]) -> None:
        self._actions = list(actions)
        self.calls: list[dict[str, object]] = []

    def translate(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        self.calls.append(
            {
                "endpoint": endpoint,
                "api_key": api_key,
                "timeout_seconds": timeout_seconds,
                "payload": dict(payload),
            }
        )
        if not self._actions:
            raise AssertionError("No scripted transport action left")
        action = self._actions.pop(0)
        if isinstance(action, Exception):
            raise action
        if isinstance(action, dict):
            return action
        raise AssertionError(f"Unsupported scripted action: {action!r}")


class TranslationApiAdapterTests(unittest.TestCase):
    def test_requires_api_key_for_openai_provider(self) -> None:
        adapter = OpenAICompatibleTranslationAdapter(
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key=None,
            timeout_seconds=30.0,
            retry_attempts=0,
        )
        request = TranslationRequest(
            session_id="s-1",
            segment_id="seg-1",
            source_text="hello",
            source_language="en",
            target_language="zh-CN",
            context_window=[],
        )
        with self.assertRaises(ContractError) as context:
            adapter.translate(request)
        self.assertEqual(context.exception.code, ErrorCode.AUTH_INVALID)

    def test_successful_translation_sends_expected_payload(self) -> None:
        transport = ScriptedTranslationTransport(actions=[{"translated_text": "你好"}])
        adapter = OpenAICompatibleTranslationAdapter(
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=12.5,
            retry_attempts=0,
            transport=transport,
        )
        request = TranslationRequest(
            session_id="s-2",
            segment_id="seg-2",
            source_text="hello world",
            source_language="en",
            target_language="zh-CN",
            context_window=["greeting context"],
        )
        result = adapter.translate(request)
        self.assertEqual(result.translated_text, "你好")
        self.assertEqual(result.target_language, "zh-CN")
        self.assertEqual(result.metadata["provider"], "openai_compatible")
        self.assertEqual(result.metadata["model"], "gpt-4.1-mini")

        self.assertEqual(len(transport.calls), 1)
        call = transport.calls[0]
        self.assertEqual(call["endpoint"], "https://api.openai.com/v1/translations")
        self.assertEqual(call["api_key"], "k")
        self.assertEqual(call["timeout_seconds"], 12.5)
        payload = call["payload"]
        self.assertEqual(payload["model"], "gpt-4.1-mini")
        self.assertEqual(payload["source_text"], "hello world")
        self.assertEqual(payload["source_language"], "en")
        self.assertEqual(payload["target_language"], "zh-CN")
        self.assertEqual(payload["context_window"], ["greeting context"])
        self.assertEqual(payload["session_id"], "s-2")
        self.assertEqual(payload["segment_id"], "seg-2")

    def test_timeout_retry_then_success(self) -> None:
        transport = ScriptedTranslationTransport(
            actions=[
                TimeoutError("upstream timeout"),
                {"translated_text": "你好，世界"},
            ]
        )
        adapter = OpenAICompatibleTranslationAdapter(
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=5.0,
            retry_attempts=1,
            transport=transport,
        )
        request = TranslationRequest(
            session_id="s-3",
            segment_id="seg-3",
            source_text="hello",
            source_language="en",
            target_language="zh-CN",
            context_window=[],
        )
        result = adapter.translate(request)
        self.assertEqual(result.translated_text, "你好，世界")
        self.assertEqual(len(transport.calls), 2)

    def test_timeout_exhaustion_maps_to_network_error(self) -> None:
        transport = ScriptedTranslationTransport(
            actions=[
                TimeoutError("first timeout"),
                TimeoutError("second timeout"),
            ]
        )
        adapter = OpenAICompatibleTranslationAdapter(
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=3.0,
            retry_attempts=1,
            transport=transport,
        )
        request = TranslationRequest(
            session_id="s-4",
            segment_id="seg-4",
            source_text="hello",
            source_language="en",
            target_language="zh-CN",
            context_window=[],
        )
        with self.assertRaises(ContractError) as context:
            adapter.translate(request)
        self.assertEqual(context.exception.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertEqual(context.exception.details.get("failure_type"), "network")
        self.assertEqual(context.exception.details.get("attempts"), 2)
        self.assertEqual(len(transport.calls), 2)

    def test_invalid_payload_missing_translated_text_is_validation_failed(self) -> None:
        transport = ScriptedTranslationTransport(actions=[{"result": "missing_field"}])
        adapter = OpenAICompatibleTranslationAdapter(
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=30.0,
            retry_attempts=0,
            transport=transport,
        )
        request = TranslationRequest(
            session_id="s-5",
            segment_id="seg-5",
            source_text="hello",
            source_language="en",
            target_language="zh-CN",
            context_window=[],
        )
        with self.assertRaises(ContractError) as context:
            adapter.translate(request)
        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)


if __name__ == "__main__":
    unittest.main()

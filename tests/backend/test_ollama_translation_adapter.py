from __future__ import annotations

import unittest
from typing import Mapping

from packages.contracts import ContractError, ErrorCode, TranslationRequest
from services.backend.adapters.translation import OllamaTranslationAdapter


class ScriptedOllamaTransport:
    def __init__(self, actions: list[object]) -> None:
        self._actions = list(actions)
        self.calls: list[dict[str, object]] = []

    def generate(
        self,
        *,
        endpoint: str,
        timeout_seconds: float,
        payload: Mapping[str, object],
    ) -> Mapping[str, object]:
        self.calls.append(
            {
                "endpoint": endpoint,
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


class OllamaTranslationAdapterTests(unittest.TestCase):
    def _request(self) -> TranslationRequest:
        return TranslationRequest(
            session_id="s-ollama",
            segment_id="seg-1",
            source_text="hello world",
            source_language="en",
            target_language="zh-CN",
            context_window=["greeting context"],
        )

    def test_successful_ollama_translation_sends_generate_payload(self) -> None:
        transport = ScriptedOllamaTransport(actions=[{"response": "你好，世界"}])
        adapter = OllamaTranslationAdapter(
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            timeout_seconds=4.0,
            retry_attempts=0,
            transport=transport,
        )
        result = adapter.translate(self._request())
        self.assertEqual(result.translated_text, "你好，世界")
        self.assertEqual(result.metadata["provider"], "ollama")
        self.assertEqual(result.metadata["mode"], "ollama_generate")
        self.assertEqual(len(transport.calls), 1)
        call = transport.calls[0]
        self.assertEqual(call["endpoint"], "http://127.0.0.1:11434/api/generate")
        self.assertEqual(call["timeout_seconds"], 4.0)
        payload = call["payload"]
        self.assertEqual(payload["model"], "qwen2.5:7b")
        self.assertEqual(payload["stream"], False)
        self.assertIn("Translate text from en to zh-CN.", str(payload["prompt"]))
        self.assertIn("Text:\nhello world", str(payload["prompt"]))

    def test_timeout_retry_then_success(self) -> None:
        transport = ScriptedOllamaTransport(
            actions=[
                TimeoutError("timeout"),
                {"response": "你好"},
            ]
        )
        adapter = OllamaTranslationAdapter(
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            timeout_seconds=2.0,
            retry_attempts=1,
            transport=transport,
        )
        result = adapter.translate(self._request())
        self.assertEqual(result.translated_text, "你好")
        self.assertEqual(len(transport.calls), 2)

    def test_timeout_exhaustion_maps_to_network_error(self) -> None:
        transport = ScriptedOllamaTransport(
            actions=[
                TimeoutError("first timeout"),
                TimeoutError("second timeout"),
            ]
        )
        adapter = OllamaTranslationAdapter(
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            timeout_seconds=2.0,
            retry_attempts=1,
            transport=transport,
        )
        with self.assertRaises(ContractError) as context:
            adapter.translate(self._request())
        self.assertEqual(context.exception.code, ErrorCode.NETWORK_UNAVAILABLE)
        self.assertEqual(context.exception.details.get("failure_type"), "network")
        self.assertEqual(context.exception.details.get("attempts"), 2)

    def test_invalid_payload_is_validation_failed(self) -> None:
        transport = ScriptedOllamaTransport(actions=[{"result": "missing"}])
        adapter = OllamaTranslationAdapter(
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            timeout_seconds=3.0,
            retry_attempts=0,
            transport=transport,
        )
        with self.assertRaises(ContractError) as context:
            adapter.translate(self._request())
        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)


if __name__ == "__main__":
    unittest.main()

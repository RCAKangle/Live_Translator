import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from packages.contracts import (
    AsrEngine,
    AudioCapture,
    AudioFrame,
    ContractError,
    EntryStatus,
    ErrorCode,
    ExportDocument,
    Exporter,
    SegmentState,
    SessionEntry,
    SessionStore,
    TranscriptSegment,
    TranslationEngine,
    TranslationRequest,
)
from services.backend.adapters import TranslationAdapter, build_translation_adapter
from services.backend.config.schema import ProviderConfig, ProviderKind


class FakeTranslationTransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def translate(
        self,
        *,
        endpoint: str,
        api_key: str,
        timeout_seconds: float,
        payload: dict[str, object],
    ) -> dict[str, object]:
        self.calls.append(
            {
                "endpoint": endpoint,
                "api_key": api_key,
                "timeout_seconds": timeout_seconds,
                "payload": dict(payload),
            }
        )
        model = str(payload.get("model", "unknown"))
        source_text = str(payload.get("source_text", ""))
        return {"translated_text": f"[api:{model}] {source_text}"}


class FakeOllamaTranslationTransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def generate(
        self,
        *,
        endpoint: str,
        timeout_seconds: float,
        payload: dict[str, object],
    ) -> dict[str, object]:
        self.calls.append(
            {
                "endpoint": endpoint,
                "timeout_seconds": timeout_seconds,
                "payload": dict(payload),
            }
        )
        model = str(payload.get("model", "unknown"))
        prompt = str(payload.get("prompt", ""))
        marker = "Text:\n"
        source_text = prompt.split(marker, 1)[1] if marker in prompt else prompt
        source_text = source_text.strip()
        return {"response": f"[ollama:{model}] {source_text}"}


class MockAudioCapture:
    def __init__(self, session_id: str) -> None:
        self._started = False
        self._frames = [
            AudioFrame(
                session_id=session_id,
                sequence_id=1,
                timestamp_ms=1000,
                sample_rate=16000,
                channels=1,
                pcm_bytes=b"pcm",
            )
        ]

    def start(self) -> None:
        self._started = True

    def stop(self) -> None:
        self._started = False

    def read_frame(self) -> AudioFrame | None:
        if not self._started or not self._frames:
            return None
        return self._frames.pop(0)


class MockAsrEngine:
    def transcribe(self, frame: AudioFrame):
        return [
            TranscriptSegment(
                session_id=frame.session_id,
                segment_id=f"seg-{frame.sequence_id}",
                state=SegmentState.FINAL,
                source_language="en",
                text="hello world",
                started_at_ms=frame.timestamp_ms,
                ended_at_ms=frame.timestamp_ms + 500,
            )
        ]


class AdapterBackedTranslationEngine:
    def __init__(self, adapter: TranslationAdapter) -> None:
        self._adapter = adapter

    def translate(self, request: TranslationRequest):
        return self._adapter.translate(request)


class MemorySessionStore:
    def __init__(self) -> None:
        self._items: list[SessionEntry] = []

    def append(self, entry: SessionEntry) -> None:
        self._items.append(entry)

    def list_entries(self, session_id: str):
        return [entry for entry in self._items if entry.session_id == session_id]


class TxtExporter:
    def export_txt(self, document: ExportDocument, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        for entry in document.entries:
            lines.append(f"[{entry.started_at_ms}-{entry.ended_at_ms}] {entry.source_text}")
            lines.append(f"-> {entry.translated_text or ''}")
        destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return destination


class ModuleContractsTests(unittest.TestCase):
    @contextmanager
    def workspace_temp_dir(self):
        base_dir = Path("tests") / ".tmp"
        base_dir.mkdir(parents=True, exist_ok=True)
        case_dir = base_dir / f"case_{uuid.uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        try:
            yield case_dir
        finally:
            shutil.rmtree(case_dir, ignore_errors=True)

    def test_protocol_runtime_contracts(self) -> None:
        session_id = "s-1"
        capture = MockAudioCapture(session_id)
        asr = MockAsrEngine()
        provider = ProviderConfig(
            kind=ProviderKind.OPENAI_COMPATIBLE,
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=30.0,
        )
        translator = AdapterBackedTranslationEngine(
            build_translation_adapter(provider, transport=FakeTranslationTransport())
        )
        store = MemorySessionStore()
        exporter = TxtExporter()

        self.assertIsInstance(capture, AudioCapture)
        self.assertIsInstance(asr, AsrEngine)
        self.assertIsInstance(translator, TranslationEngine)
        self.assertIsInstance(store, SessionStore)
        self.assertIsInstance(exporter, Exporter)

    def test_mock_adapter_pipeline(self) -> None:
        session_id = "s-2"
        capture = MockAudioCapture(session_id)
        asr = MockAsrEngine()
        provider = ProviderConfig(
            kind=ProviderKind.OLLAMA,
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            api_key=None,
            timeout_seconds=30.0,
        )
        translator = AdapterBackedTranslationEngine(
            build_translation_adapter(
                provider,
                ollama_transport=FakeOllamaTranslationTransport(),
            )
        )
        store = MemorySessionStore()
        exporter = TxtExporter()

        capture.start()
        frame = capture.read_frame()
        self.assertIsNotNone(frame)
        segments = asr.transcribe(frame)
        self.assertEqual(len(segments), 1)

        segment = segments[0]
        result = translator.translate(
            TranslationRequest(
                session_id=segment.session_id,
                segment_id=segment.segment_id,
                source_text=segment.text,
                source_language=segment.source_language,
                target_language="zh-CN",
                context_window=[],
            )
        )
        self.assertIn("[ollama:qwen2.5:7b]", result.translated_text)

        store.append(
            SessionEntry(
                session_id=segment.session_id,
                segment_id=segment.segment_id,
                status=EntryStatus.TRANSLATED,
                source_text=segment.text,
                translated_text=result.translated_text,
                source_language=segment.source_language,
                target_language=result.target_language,
                started_at_ms=segment.started_at_ms,
                ended_at_ms=segment.ended_at_ms,
            )
        )
        entries = store.list_entries(session_id)
        self.assertEqual(len(entries), 1)

        with self.workspace_temp_dir() as temp_dir:
            output = exporter.export_txt(
                ExportDocument(session_id=session_id, entries=list(entries), include_timestamps=True),
                temp_dir / "exports" / "session.txt",
            )
            self.assertTrue(output.exists())
            text = output.read_text(encoding="utf-8")
            self.assertIn("hello world", text)
            self.assertIn("[ollama:qwen2.5:7b]", text)

    def test_adapter_factory_supports_api_and_local_modes(self) -> None:
        request = TranslationRequest(
            session_id="s-3",
            segment_id="seg-1",
            source_text="hello",
            source_language="en",
            target_language="zh-CN",
            context_window=[],
        )

        api_provider = ProviderConfig(
            kind=ProviderKind.OPENAI_COMPATIBLE,
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key="k",
            timeout_seconds=30.0,
        )
        api_adapter = build_translation_adapter(api_provider, transport=FakeTranslationTransport())
        api_result = api_adapter.translate(request)
        self.assertIn("[api:gpt-4.1-mini]", api_result.translated_text)

        local_provider = ProviderConfig(
            kind=ProviderKind.OLLAMA,
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434",
            api_key=None,
            timeout_seconds=30.0,
        )
        local_adapter = build_translation_adapter(
            local_provider,
            ollama_transport=FakeOllamaTranslationTransport(),
        )
        local_result = local_adapter.translate(request)
        self.assertIn("[ollama:qwen2.5:7b]", local_result.translated_text)

    def test_error_contract_for_missing_api_key(self) -> None:
        request = TranslationRequest(
            session_id="s-4",
            segment_id="seg-1",
            source_text="hello",
            source_language="en",
            target_language="zh-CN",
            context_window=[],
        )
        provider = ProviderConfig(
            kind=ProviderKind.OPENAI_COMPATIBLE,
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key=None,
            timeout_seconds=30.0,
        )
        adapter = build_translation_adapter(provider)

        with self.assertRaises(ContractError) as context:
            adapter.translate(request)

        self.assertEqual(context.exception.code, ErrorCode.AUTH_INVALID)


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from packages.contracts import EntryStatus, ExportDocument, SessionEntry
from services.backend.export import SessionJournalTxtExporter, SessionTxtExporter


class TxtExportFormatTests(unittest.TestCase):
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

    def _sample_entry(self) -> SessionEntry:
        return SessionEntry(
            session_id="session-1",
            segment_id="seg-1",
            status=EntryStatus.TRANSLATED,
            source_text="你好，世界",
            translated_text="hello world",
            source_language="zh-CN",
            target_language="en",
            started_at_ms=1234,
            ended_at_ms=2345,
        )

    def test_export_txt_includes_timestamp_source_and_translation(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            exporter = SessionTxtExporter()
            output_path = temp_dir / "exports" / "session.txt"
            exporter.export_txt(
                ExportDocument(
                    session_id="session-1",
                    entries=[self._sample_entry()],
                    include_timestamps=True,
                ),
                output_path,
            )
            text = output_path.read_text(encoding="utf-8")
            self.assertIn("[00:00:01.234 - 00:00:02.345] 原文: 你好，世界", text)
            self.assertIn("[00:00:01.234 - 00:00:02.345] 译文: hello world", text)

    def test_export_txt_can_disable_timestamps(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            exporter = SessionTxtExporter()
            output_path = temp_dir / "exports" / "session_no_ts.txt"
            exporter.export_txt(
                ExportDocument(
                    session_id="session-1",
                    entries=[self._sample_entry()],
                    include_timestamps=False,
                ),
                output_path,
            )
            text = output_path.read_text(encoding="utf-8")
            self.assertIn("原文: 你好，世界", text)
            self.assertIn("译文: hello world", text)
            self.assertNotIn("[00:00:01.234 - 00:00:02.345]", text)

    def test_export_from_journal_jsonl(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            journal_path = temp_dir / "sessions" / "session-1.jsonl"
            journal_path.parent.mkdir(parents=True, exist_ok=True)
            record = {
                "entry_id": 1,
                "source_text": "测试原文",
                "translated_text": "test translation",
                "status": "translated",
                "created_at_ms": 4321,
                "session_id": "session-1",
            }
            journal_path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")

            output_path = temp_dir / "exports" / "session-1.txt"
            exporter = SessionJournalTxtExporter()
            exporter.export_from_journal(
                journal_path=journal_path,
                destination=output_path,
                include_timestamps=True,
            )

            text = output_path.read_text(encoding="utf-8")
            self.assertIn("原文: 测试原文", text)
            self.assertIn("译文: test translation", text)
            self.assertIn("[00:00:04.321 - 00:00:04.321]", text)


if __name__ == "__main__":
    unittest.main()

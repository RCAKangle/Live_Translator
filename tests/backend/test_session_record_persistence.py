import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.config import ConfigManager


class SessionRecordPersistenceTests(unittest.TestCase):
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

    def _build_app_with_export_dir(self, temp_dir: Path) -> tuple[object, Path]:
        config_path = temp_dir / "runtime" / "config" / "app_config.json"
        manager = ConfigManager(config_path)
        config = manager.load()
        export_dir = temp_dir / "runtime" / "exports_for_tests"
        config.export.directory = str(export_dir)
        manager.save(config)
        return create_app(config_path=config_path), export_dir

    def test_session_entries_are_persisted_as_utf8_jsonl(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app, _ = self._build_app_with_export_dir(temp_dir)
            with TestClient(app) as client:
                started = client.post("/api/session/start")
                self.assertEqual(started.status_code, 200)
                started_payload = started.json()
                self.assertTrue(Path(started_payload["journal_path"]).exists())

                append = client.post(
                    "/api/session/entries/mock",
                    params={
                        "source_text": "你好，世界",
                        "translated_text": "hello world",
                        "status": "translated",
                    },
                )
                self.assertEqual(append.status_code, 200)

                stopped = client.post("/api/session/stop")
                self.assertEqual(stopped.status_code, 200)
                stopped_payload = stopped.json()
                self.assertEqual(stopped_payload["journal_entries"], 1)

                journal_path = Path(stopped_payload["journal_path"])
                self.assertTrue(journal_path.exists())
                content = journal_path.read_text(encoding="utf-8").strip()
                self.assertTrue(content)
                record = json.loads(content)
                self.assertEqual(record["source_text"], "你好，世界")
                self.assertEqual(record["translated_text"], "hello world")
                self.assertEqual(record["status"], "translated")
                self.assertTrue(record["session_id"])

    def test_each_session_uses_its_own_journal_file(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app, _ = self._build_app_with_export_dir(temp_dir)
            with TestClient(app) as client:
                first_started = client.post("/api/session/start").json()
                client.post("/api/session/entries/mock", params={"source_text": "line one"})
                first_stopped = client.post("/api/session/stop").json()

                second_started = client.post("/api/session/start").json()
                client.post("/api/session/entries/mock", params={"source_text": "line two"})
                second_stopped = client.post("/api/session/stop").json()

            first_path = Path(first_stopped["journal_path"])
            second_path = Path(second_stopped["journal_path"])
            self.assertNotEqual(first_started["session_id"], second_started["session_id"])
            self.assertNotEqual(first_path, second_path)
            self.assertTrue(first_path.exists())
            self.assertTrue(second_path.exists())

    def test_stop_without_active_session_returns_empty_persistence_info(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app, _ = self._build_app_with_export_dir(temp_dir)
            with TestClient(app) as client:
                stopped = client.post("/api/session/stop")
            self.assertEqual(stopped.status_code, 200)
            payload = stopped.json()
            self.assertIsNone(payload["journal_path"])
            self.assertEqual(payload["journal_entries"], 0)


if __name__ == "__main__":
    unittest.main()

import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.config import ConfigManager


class SessionExportWorkflowTests(unittest.TestCase):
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

    def _build_app(
        self,
        temp_dir: Path,
        *,
        auto_save: bool,
        include_timestamps: bool,
    ):
        config_path = temp_dir / "runtime" / "config" / "app_config.json"
        manager = ConfigManager(config_path)
        config = manager.load()
        config.export.directory = str(temp_dir / "runtime" / "exports_for_tests")
        config.export.auto_save = auto_save
        config.export.include_timestamps = include_timestamps
        manager.save(config)
        return create_app(config_path=config_path)

    def test_stop_triggers_auto_export_when_enabled(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = self._build_app(temp_dir, auto_save=True, include_timestamps=True)
            with TestClient(app) as client:
                client.post("/api/session/start")
                client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "自动导出原文", "translated_text": "auto export translation"},
                )
                stopped = client.post("/api/session/stop")
            self.assertEqual(stopped.status_code, 200)
            payload = stopped.json()
            self.assertTrue(payload["auto_export_path"])
            export_path = Path(payload["auto_export_path"])
            self.assertTrue(export_path.exists())
            text = export_path.read_text(encoding="utf-8")
            self.assertIn("原文: 自动导出原文", text)
            self.assertIn("译文: auto export translation", text)
            self.assertIn("[", text)

    def test_stop_without_auto_save_skips_auto_export(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = self._build_app(temp_dir, auto_save=False, include_timestamps=True)
            with TestClient(app) as client:
                client.post("/api/session/start")
                client.post("/api/session/entries/mock", params={"source_text": "line-1"})
                stopped = client.post("/api/session/stop")
            self.assertEqual(stopped.status_code, 200)
            self.assertIsNone(stopped.json()["auto_export_path"])

    def test_manual_export_supports_active_or_latest_session(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = self._build_app(temp_dir, auto_save=False, include_timestamps=False)
            with TestClient(app) as client:
                started = client.post("/api/session/start").json()
                client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "手动导出原文", "translated_text": "manual export translation"},
                )
                exported = client.post("/api/session/export/txt", params={"output_name": "manual_result"}).json()
                self.assertEqual(exported["state"], "exported")
                self.assertEqual(exported["session_id"], started["session_id"])
                output_path = Path(exported["output_path"])
                self.assertTrue(output_path.exists())
                text = output_path.read_text(encoding="utf-8")
                self.assertIn("原文: 手动导出原文", text)
                self.assertIn("译文: manual export translation", text)
                self.assertNotIn("[00:", text)

                client.post("/api/session/stop")
                exported_latest = client.post("/api/session/export/txt").json()
                self.assertEqual(exported_latest["state"], "exported")
                self.assertEqual(exported_latest["session_id"], started["session_id"])

    def test_manual_export_rejects_when_no_session_journal(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = self._build_app(temp_dir, auto_save=False, include_timestamps=True)
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post("/api/session/export/txt")
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

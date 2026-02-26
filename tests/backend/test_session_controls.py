import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class SessionControlTests(unittest.TestCase):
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

    def test_pause_resume_stop_flow(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                ui = client.get("/ui")
                self.assertEqual(ui.status_code, 200)
                self.assertIn("Pause Session", ui.text)
                self.assertIn("Clear Screen", ui.text)

                started = client.post("/api/session/start")
                self.assertEqual(started.status_code, 200)
                self.assertTrue(started.json()["running"])
                self.assertFalse(started.json()["paused"])

                paused = client.post("/api/session/pause")
                self.assertEqual(paused.status_code, 200)
                self.assertEqual(paused.json()["state"], "paused")
                self.assertFalse(paused.json()["running"])
                self.assertTrue(paused.json()["paused"])

                resumed = client.post("/api/session/start")
                self.assertEqual(resumed.status_code, 200)
                self.assertEqual(resumed.json()["message"], "resumed")
                self.assertTrue(resumed.json()["running"])
                self.assertFalse(resumed.json()["paused"])

                stopped = client.post("/api/session/stop")
                self.assertEqual(stopped.status_code, 200)
                self.assertEqual(stopped.json()["state"], "stopped")
                self.assertFalse(stopped.json()["running"])
                self.assertFalse(stopped.json()["paused"])

    def test_pause_requires_active_session(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post("/api/session/pause")
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")

    def test_clear_resets_subtitle_entries(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "line one", "translated_text": "第一行"},
                )
                client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "line two", "translated_text": "第二行"},
                )
                before_clear = client.get("/api/session/entries").json()
                self.assertEqual(before_clear["count"], 2)

                cleared = client.post("/api/session/clear")
                self.assertEqual(cleared.status_code, 200)
                self.assertEqual(cleared.json()["state"], "cleared")
                self.assertEqual(cleared.json()["cleared_count"], 2)

                after_clear = client.get("/api/session/entries").json()
                self.assertEqual(after_clear["count"], 0)


if __name__ == "__main__":
    unittest.main()

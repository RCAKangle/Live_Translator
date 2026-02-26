import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class RealtimeDualColumnDisplayTests(unittest.TestCase):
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

    def test_ui_contains_dual_column_subtitle_feed(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/ui")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Original", response.text)
            self.assertIn("Translation", response.text)
            self.assertIn("subtitleFeed", response.text)
            self.assertIn("/api/session/entries", response.text)

    def test_session_entries_endpoint_returns_source_and_translation_rows(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                append_one = client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "hello world", "translated_text": "你好，世界"},
                )
                self.assertEqual(append_one.status_code, 200)

                append_two = client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "how are you", "translated_text": "你好吗"},
                )
                self.assertEqual(append_two.status_code, 200)

                feed = client.get("/api/session/entries")
                self.assertEqual(feed.status_code, 200)
                payload = feed.json()
                self.assertEqual(payload["count"], 2)
                self.assertTrue(payload["session_active"])
                self.assertEqual(payload["entries"][0]["source_text"], "hello world")
                self.assertEqual(payload["entries"][0]["translated_text"], "你好，世界")
                self.assertEqual(payload["entries"][1]["source_text"], "how are you")
                self.assertEqual(payload["entries"][1]["translated_text"], "你好吗")

    def test_append_entry_requires_active_session(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "hello", "translated_text": "你好"},
                )
            self.assertEqual(response.status_code, 400)
            payload = response.json()
            self.assertEqual(payload["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()


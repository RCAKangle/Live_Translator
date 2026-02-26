import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class TextStatusMarkerTests(unittest.TestCase):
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

    def test_ui_contains_status_marker_labels(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/ui")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Recognizing", response.text)
            self.assertIn("Translated", response.text)
            self.assertIn("status-chip", response.text)

    def test_entries_can_carry_all_processing_statuses(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                statuses = ["recognizing", "recognized", "translating", "translated"]
                for idx, status in enumerate(statuses, start=1):
                    response = client.post(
                        "/api/session/entries/mock",
                        params={
                            "source_text": f"line {idx}",
                            "translated_text": f"line zh {idx}" if status == "translated" else "",
                            "status": status,
                        },
                    )
                    self.assertEqual(response.status_code, 200)
                entries = client.get("/api/session/entries").json()["entries"]
                self.assertEqual([item["status"] for item in entries], statuses)

    def test_invalid_status_is_rejected(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                client.post("/api/session/start")
                response = client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "line", "status": "bad_status"},
                )
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()


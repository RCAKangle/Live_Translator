import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class SourceLanguageSwitchTests(unittest.TestCase):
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

    def test_get_asr_language_returns_default_auto_detect(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/api/asr/language")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["source_language"], "auto")
            self.assertTrue(payload["auto_detect_source"])

    def test_set_asr_language_can_switch_to_manual_mode(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)

            with TestClient(app) as client:
                updated = client.post(
                    "/api/asr/language",
                    params={"source_language": "en", "auto_detect_source": False},
                )
                self.assertEqual(updated.status_code, 200)
                payload = updated.json()
                self.assertEqual(payload["source_language"], "en")
                self.assertFalse(payload["auto_detect_source"])

                fetched = client.get("/api/asr/language").json()
                self.assertEqual(fetched["source_language"], "en")
                self.assertFalse(fetched["auto_detect_source"])

            persisted = config_path.read_text(encoding="utf-8")
            self.assertIn('"source_language": "en"', persisted)
            self.assertIn('"auto_detect_source": false', persisted)

    def test_set_asr_language_rejects_invalid_auto_detect_combo(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post(
                    "/api/asr/language",
                    params={"source_language": "en", "auto_detect_source": True},
                )
            self.assertEqual(response.status_code, 400)
            payload = response.json()
            self.assertEqual(payload["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

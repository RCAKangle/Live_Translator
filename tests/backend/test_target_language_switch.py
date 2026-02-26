import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class TargetLanguageSwitchTests(unittest.TestCase):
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

    def test_get_translation_language_returns_default_target(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/api/translation/language")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["target_language"], "zh-CN")

    def test_set_translation_language_can_switch_target(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)

            with TestClient(app) as client:
                updated = client.post("/api/translation/language", params={"target_language": "ja"})
                self.assertEqual(updated.status_code, 200)
                self.assertEqual(updated.json()["target_language"], "ja")

                fetched = client.get("/api/translation/language")
                self.assertEqual(fetched.status_code, 200)
                self.assertEqual(fetched.json()["target_language"], "ja")

            persisted = config_path.read_text(encoding="utf-8")
            self.assertIn('"target_language": "ja"', persisted)

    def test_set_translation_language_rejects_empty_value(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post("/api/translation/language", params={"target_language": "   "})
            self.assertEqual(response.status_code, 400)
            payload = response.json()
            self.assertEqual(payload["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()


import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class BasicSettingsPanelTests(unittest.TestCase):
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

    def test_ui_contains_basic_settings_controls(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/ui")
            self.assertEqual(response.status_code, 200)
            self.assertIn("Basic Settings", response.text)
            self.assertIn("saveSettingsBtn", response.text)
            self.assertIn("/api/settings/basic", response.text)

    def test_get_basic_settings_defaults(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/api/settings/basic")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertFalse(payload["api_key_configured"])
            self.assertIsNone(payload["api_key_preview"])
            self.assertEqual(payload["source_language"], "auto")
            self.assertTrue(payload["auto_detect_source"])
            self.assertEqual(payload["target_language"], "zh-CN")
            self.assertEqual(payload["audio_source"], "system_loopback")
            self.assertTrue(payload["auto_save"])
            self.assertTrue(payload["include_timestamps"])

    def test_update_basic_settings_persists_config_and_runtime(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            with TestClient(app) as client:
                update = client.post(
                    "/api/settings/basic",
                    params={
                        "api_key": "sk-test-stage5-step5",
                        "source_language": "en",
                        "auto_detect_source": "false",
                        "target_language": "ja",
                        "audio_source": "browser",
                        "auto_save": "false",
                        "include_timestamps": "false",
                    },
                )
                self.assertEqual(update.status_code, 200)
                payload = update.json()
                self.assertTrue(payload["api_key_configured"])
                self.assertTrue(str(payload["api_key_preview"]).endswith("tep5"))
                self.assertEqual(payload["source_language"], "en")
                self.assertFalse(payload["auto_detect_source"])
                self.assertEqual(payload["target_language"], "ja")
                self.assertEqual(payload["audio_source"], "browser")
                self.assertFalse(payload["auto_save"])
                self.assertFalse(payload["include_timestamps"])

                audio_status = client.get("/api/audio/status").json()
                self.assertEqual(audio_status["source"], "browser")

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["languages"]["source_language"], "en")
            self.assertFalse(persisted["languages"]["auto_detect_source"])
            self.assertEqual(persisted["languages"]["target_language"], "ja")
            self.assertEqual(persisted["audio"]["source"], "browser")
            self.assertFalse(persisted["export"]["auto_save"])
            self.assertFalse(persisted["export"]["include_timestamps"])
            self.assertEqual(persisted["asr_provider"]["api_key"], "sk-test-stage5-step5")
            self.assertEqual(persisted["translation_provider"]["api_key"], "sk-test-stage5-step5")

    def test_update_rejects_invalid_audio_source(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post(
                    "/api/settings/basic",
                    params={"audio_source": "unsupported"},
                )
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

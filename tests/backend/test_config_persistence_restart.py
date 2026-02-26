import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class ConfigPersistenceRestartTests(unittest.TestCase):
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

    def test_basic_settings_persist_after_restart(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"

            app_first = create_app(config_path=config_path)
            with TestClient(app_first) as client:
                update = client.post(
                    "/api/settings/basic",
                    params={
                        "api_key": "sk-persist-restart-1",
                        "source_language": "en",
                        "auto_detect_source": "false",
                        "target_language": "ja",
                        "audio_source": "browser",
                        "auto_save": "false",
                        "include_timestamps": "false",
                    },
                )
                self.assertEqual(update.status_code, 200)
                client.post("/api/session/start")
                client.post("/api/session/entries/mock", params={"source_text": "line one"})
                stopped = client.post("/api/session/stop")
                self.assertIsNone(stopped.json()["auto_export_path"])

            app_second = create_app(config_path=config_path)
            with TestClient(app_second) as client:
                settings = client.get("/api/settings/basic").json()
                self.assertTrue(settings["api_key_configured"])
                self.assertEqual(settings["source_language"], "en")
                self.assertFalse(settings["auto_detect_source"])
                self.assertEqual(settings["target_language"], "ja")
                self.assertEqual(settings["audio_source"], "browser")
                self.assertFalse(settings["auto_save"])
                self.assertFalse(settings["include_timestamps"])

                audio_status = client.get("/api/audio/status").json()
                self.assertEqual(audio_status["source"], "browser")

                client.post("/api/session/start")
                client.post("/api/session/entries/mock", params={"source_text": "line two"})
                stopped = client.post("/api/session/stop")
                self.assertIsNone(stopped.json()["auto_export_path"])

                client.post(
                    "/api/settings/basic",
                    params={"auto_save": "true", "include_timestamps": "true"},
                )

            app_third = create_app(config_path=config_path)
            with TestClient(app_third) as client:
                settings = client.get("/api/settings/basic").json()
                self.assertTrue(settings["auto_save"])
                self.assertTrue(settings["include_timestamps"])
                client.post("/api/session/start")
                client.post("/api/session/entries/mock", params={"source_text": "line three"})
                stopped = client.post("/api/session/stop")
                self.assertTrue(stopped.json()["auto_export_path"])
                self.assertTrue(Path(stopped.json()["auto_export_path"]).exists())


if __name__ == "__main__":
    unittest.main()

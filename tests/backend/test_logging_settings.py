import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class LoggingSettingsTests(unittest.TestCase):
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

    def test_get_logging_settings_defaults(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/api/logging/settings")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["level"], "INFO")
            self.assertEqual(payload["max_bytes"], 1_048_576)
            self.assertEqual(payload["backup_count"], 3)

    def test_update_logging_settings_persists_and_applies_rotation(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            log_dir = temp_dir / "runtime" / "logs"
            with TestClient(app) as client:
                updated = client.post(
                    "/api/logging/settings",
                    params={"level": "warning", "max_bytes": 512, "backup_count": 1},
                )
                self.assertEqual(updated.status_code, 200)
                payload = updated.json()
                self.assertEqual(payload["level"], "WARNING")
                self.assertEqual(payload["max_bytes"], 512)
                self.assertEqual(payload["backup_count"], 1)

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["logging"]["level"], "WARNING")
            self.assertEqual(persisted["logging"]["max_bytes"], 512)
            self.assertEqual(persisted["logging"]["backup_count"], 1)

            app.state.logger.info("info-hidden")
            for idx in range(120):
                app.state.logger.warning("warn-line-%s %s", idx, "x" * 80)
            for handler in app.state.logger.handlers:
                handler.flush()

            current_log = log_dir / "backend.log"
            rotated_log = log_dir / "backend.log.1"
            self.assertTrue(current_log.exists())
            self.assertTrue(rotated_log.exists())

            all_text = current_log.read_text(encoding="utf-8") + "\n" + rotated_log.read_text(encoding="utf-8")
            self.assertIn("warn-line", all_text)
            self.assertNotIn("info-hidden", all_text)

    def test_update_logging_settings_rejects_invalid_values(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                bad_level = client.post("/api/logging/settings", params={"level": "TRACE"})
                bad_size = client.post("/api/logging/settings", params={"max_bytes": 0})
            self.assertEqual(bad_level.status_code, 400)
            self.assertEqual(bad_level.json()["error"]["code"], "validation_failed")
            self.assertEqual(bad_size.status_code, 400)
            self.assertEqual(bad_size.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

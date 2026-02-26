import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class MinimumSkeletonTests(unittest.TestCase):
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

    def test_health_endpoint_loads_config_on_startup(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)

            with TestClient(app) as client:
                response = client.get("/health")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["status"], "ok")
            self.assertFalse(payload["session_active"])
            self.assertEqual(payload["config_path"], str(config_path))
            self.assertTrue(config_path.exists())

    def test_base_ui_can_start_and_stop_mock_session(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)

            with TestClient(app) as client:
                ui_response = client.get("/ui")
                self.assertEqual(ui_response.status_code, 200)
                self.assertIn("Start Session", ui_response.text)
                self.assertIn("Stop Session", ui_response.text)

                start_response = client.post("/api/session/start")
                self.assertEqual(start_response.status_code, 200)
                start_payload = start_response.json()
                self.assertTrue(start_payload["running"])
                self.assertEqual(start_payload["state"], "running")

                stop_response = client.post("/api/session/stop")
                self.assertEqual(stop_response.status_code, 200)
                stop_payload = stop_response.json()
                self.assertFalse(stop_payload["running"])
                self.assertEqual(stop_payload["state"], "stopped")


if __name__ == "__main__":
    unittest.main()


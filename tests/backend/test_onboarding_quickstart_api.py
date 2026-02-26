import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class OnboardingQuickstartApiTests(unittest.TestCase):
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

    def test_quickstart_rejects_when_key_missing(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post("/api/onboarding/quickstart/api")

            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")

    def test_quickstart_sets_api_mode_and_keys(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            with TestClient(app) as client:
                response = client.post(
                    "/api/onboarding/quickstart/api",
                    params={"api_key": "sk-stage9-step3-quickstart"},
                )

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["state"], "api_quickstart_applied")
            self.assertEqual(payload["execution_mode"], "api")
            self.assertTrue(payload["api_mode"]["ready"])
            self.assertEqual(payload["quick_actions"]["quickstart_api"], "/api/onboarding/quickstart/api")

            persisted = config_path.read_text(encoding="utf-8")
            self.assertIn('"execution_mode": "api"', persisted)
            self.assertIn('"api_key": "sk-stage9-step3-quickstart"', persisted)

    def test_quickstart_uses_existing_key_when_not_provided(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/settings/basic", params={"api_key": "sk-existing-key"})
                response = client.post("/api/onboarding/quickstart/api")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["state"], "api_quickstart_applied")
            self.assertTrue(payload["api_mode"]["ready"])
            self.assertEqual(payload["execution_mode"], "api")


if __name__ == "__main__":
    unittest.main()

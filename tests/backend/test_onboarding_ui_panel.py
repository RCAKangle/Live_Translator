import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class OnboardingUiPanelTests(unittest.TestCase):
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

    def test_ui_contains_onboarding_controls(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/ui")

            self.assertEqual(response.status_code, 200)
            self.assertIn("Quick Start Guide", response.text)
            self.assertIn("onboardingApplyApiBtn", response.text)
            self.assertIn("onboardingQuickApiBtn", response.text)
            self.assertIn("onboardingQuickLocalBtn", response.text)
            self.assertIn("onboardingLocalModelInput", response.text)
            self.assertIn("/api/onboarding/status", response.text)
            self.assertIn("/api/runtime/mode?mode=api", response.text)
            self.assertIn("/api/onboarding/quickstart/api", response.text)
            self.assertIn("/api/onboarding/quickstart/local", response.text)

    def test_onboarding_status_exposes_api_quick_action(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/api/onboarding/status")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertIn("quick_actions", payload)
            self.assertEqual(payload["quick_actions"]["get_basic_settings"], "/api/settings/basic")
            self.assertEqual(payload["quick_actions"]["quickstart_api"], "/api/onboarding/quickstart/api")
            self.assertEqual(payload["quick_actions"]["quickstart_local"], "/api/onboarding/quickstart/local")
            self.assertIn("api_mode", payload)
            self.assertIn("local_mode", payload)


if __name__ == "__main__":
    unittest.main()

import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.local import OllamaInstallStatus, OllamaModelAvailability


class _StaticDetector:
    def __init__(self, status: OllamaInstallStatus) -> None:
        self.status = status

    def detect(self) -> OllamaInstallStatus:
        return self.status


class _StaticChecker:
    def __init__(self, *, installed: bool, available_models: list[str], detail: str = "ok") -> None:
        self.installed = installed
        self.available_models = list(available_models)
        self.detail = detail

    def check(self, target_models):  # noqa: ANN001
        names = list(target_models)
        if not self.installed:
            return OllamaModelAvailability(
                installed=False,
                detail=self.detail,
                available_models=[],
                target_models=names,
                missing_models=names,
                checked_at_ms=2,
            )
        available_set = {name.lower() for name in self.available_models}
        missing = [name for name in names if name.lower() not in available_set]
        return OllamaModelAvailability(
            installed=True,
            detail=self.detail,
            available_models=list(self.available_models),
            target_models=names,
            missing_models=missing,
            checked_at_ms=2,
        )


class OnboardingQuickstartWorkflowIntegrationTests(unittest.TestCase):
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

    def test_status_ui_and_api_quickstart_workflow(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                ui = client.get("/ui")
                status_before = client.get("/api/onboarding/status")
                fail_without_key = client.post("/api/onboarding/quickstart/api")
                quickstart = client.post(
                    "/api/onboarding/quickstart/api",
                    params={"api_key": "sk-stage9-step3-workflow"},
                )
                status_after = client.get("/api/onboarding/status")

            self.assertEqual(ui.status_code, 200)
            self.assertIn("Quick Setup API", ui.text)
            self.assertIn("Quick Setup Local", ui.text)

            self.assertEqual(status_before.status_code, 200)
            self.assertEqual(status_before.json()["quick_actions"]["quickstart_api"], "/api/onboarding/quickstart/api")
            self.assertEqual(status_before.json()["quick_actions"]["quickstart_local"], "/api/onboarding/quickstart/local")

            self.assertEqual(fail_without_key.status_code, 400)
            self.assertEqual(fail_without_key.json()["error"]["code"], "validation_failed")

            self.assertEqual(quickstart.status_code, 200)
            self.assertEqual(quickstart.json()["state"], "api_quickstart_applied")
            self.assertTrue(quickstart.json()["api_mode"]["ready"])

            self.assertEqual(status_after.status_code, 200)
            self.assertTrue(status_after.json()["api_mode"]["ready"])
            self.assertFalse(status_after.json()["needs_onboarding"])

    def test_local_quickstart_path_returns_applied_or_blocked_by_dependency(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=False, version=None, detail="missing", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=False, available_models=[], detail="missing")
            with TestClient(app) as client:
                blocked = client.post(
                    "/api/onboarding/quickstart/local",
                    params={"model": "qwen2.5:7b", "fallback_to_api": "false"},
                )
                fallback = client.post(
                    "/api/onboarding/quickstart/local",
                    params={"model": "qwen2.5:7b", "fallback_to_api": "true"},
                )

            self.assertEqual(blocked.status_code, 200)
            self.assertEqual(blocked.json()["state"], "local_quickstart_blocked")
            self.assertEqual(blocked.json()["reason"], "local_dependency_not_ready")

            self.assertEqual(fallback.status_code, 200)
            self.assertEqual(fallback.json()["state"], "local_quickstart_fallback_api")
            self.assertTrue(fallback.json()["fallback_applied"])
            self.assertEqual(fallback.json()["execution_mode"], "api")


if __name__ == "__main__":
    unittest.main()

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


class OnboardingStatusTests(unittest.TestCase):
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

    def test_status_requires_onboarding_when_api_and_local_not_ready(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=False, version=None, detail="missing", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=False, available_models=[], detail="missing")
            with TestClient(app) as client:
                response = client.get("/api/onboarding/status")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertTrue(payload["needs_onboarding"])
            self.assertEqual(payload["recommended_mode"], "api")
            self.assertFalse(payload["api_mode"]["ready"])
            self.assertEqual(payload["local_mode"]["guidance"]["stage"], "install_missing")
            self.assertIn("get_basic_settings", payload["quick_actions"])

    def test_status_turns_ready_after_api_key_configured(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=False, version=None, detail="missing", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=False, available_models=[], detail="missing")
            with TestClient(app) as client:
                client.post("/api/settings/basic", params={"api_key": "sk-stage9-step3"})
                response = client.get("/api/onboarding/status")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertFalse(payload["needs_onboarding"])
            self.assertEqual(payload["recommended_mode"], "api")
            self.assertTrue(payload["api_mode"]["ready"])

    def test_status_prefers_local_when_local_ready_and_execution_local(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=True, version="0.6.0", detail="ok", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=True, available_models=["qwen2.5:7b"])
            with TestClient(app) as client:
                switched = client.post("/api/runtime/mode", params={"mode": "local"})
                self.assertEqual(switched.status_code, 200)
                response = client.get("/api/onboarding/status")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertFalse(payload["needs_onboarding"])
            self.assertEqual(payload["execution_mode"], "local")
            self.assertEqual(payload["recommended_mode"], "local")
            self.assertTrue(payload["local_mode"]["ready"])


if __name__ == "__main__":
    unittest.main()

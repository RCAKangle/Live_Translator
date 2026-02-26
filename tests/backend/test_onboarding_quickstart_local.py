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


class OnboardingQuickstartLocalTests(unittest.TestCase):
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

    def test_local_quickstart_applies_when_dependencies_ready(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=True, version="0.6.0", detail="ok", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=True, available_models=["qwen2.5:7b"])
            with TestClient(app) as client:
                response = client.post(
                    "/api/onboarding/quickstart/local",
                    params={"model": "qwen2.5:7b", "fallback_to_api": "false"},
                )

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["state"], "local_quickstart_applied")
            self.assertEqual(payload["execution_mode"], "local")
            self.assertTrue(payload["local_mode"]["ready"])
            self.assertEqual(payload["target_models"], ["qwen2.5:7b"])

            persisted = config_path.read_text(encoding="utf-8")
            self.assertIn('"execution_mode": "local"', persisted)
            self.assertIn('"kind": "ollama"', persisted)

    def test_local_quickstart_blocked_when_dependency_missing(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=False, version=None, detail="missing", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=False, available_models=[], detail="missing")
            with TestClient(app) as client:
                response = client.post(
                    "/api/onboarding/quickstart/local",
                    params={"fallback_to_api": "false"},
                )

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["state"], "local_quickstart_blocked")
            self.assertTrue(payload["blocked"])
            self.assertEqual(payload["reason"], "local_dependency_not_ready")
            self.assertEqual(payload["execution_mode"], "api")

    def test_local_quickstart_fallback_api_when_enabled(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=False, version=None, detail="missing", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=False, available_models=[], detail="missing")
            with TestClient(app) as client:
                response = client.post(
                    "/api/onboarding/quickstart/local",
                    params={"fallback_to_api": "true"},
                )

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["state"], "local_quickstart_fallback_api")
            self.assertTrue(payload["fallback_applied"])
            self.assertEqual(payload["execution_mode"], "api")


if __name__ == "__main__":
    unittest.main()

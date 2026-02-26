import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.config import ConfigManager
from services.backend.config.schema import ExecutionMode, ProviderKind
from services.backend.local import (
    OllamaInstallStatus,
    OllamaModelAvailability,
    build_ollama_dependency_guidance,
)


class _StaticDetector:
    def __init__(self, status: OllamaInstallStatus) -> None:
        self.status = status

    def detect(self) -> OllamaInstallStatus:
        return self.status


class _StaticChecker:
    def __init__(self, status: OllamaModelAvailability) -> None:
        self.status = status
        self.calls: list[list[str]] = []

    def check(self, target_models):  # noqa: ANN001
        self.calls.append(list(target_models))
        return self.status


class OllamaDependencyGuidanceTests(unittest.TestCase):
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

    def test_build_guidance_for_missing_installation(self) -> None:
        install = OllamaInstallStatus(installed=False, version=None, detail="not found", checked_at_ms=1)
        model = OllamaModelAvailability(
            installed=False,
            detail="not found",
            available_models=[],
            target_models=["qwen2.5:7b"],
            missing_models=["qwen2.5:7b"],
            checked_at_ms=2,
        )
        guidance = build_ollama_dependency_guidance(install_status=install, model_status=model)
        payload = guidance.to_dict()
        self.assertFalse(payload["ready"])
        self.assertEqual(payload["stage"], "install_missing")
        self.assertIn("download", str(payload["steps"][0]["url"]).lower())

    def test_build_guidance_for_missing_models(self) -> None:
        install = OllamaInstallStatus(installed=True, version="0.5.7", detail="ok", checked_at_ms=1)
        model = OllamaModelAvailability(
            installed=True,
            detail="ok",
            available_models=["qwen2.5:7b"],
            target_models=["qwen2.5:7b", "gemma3:4b"],
            missing_models=["gemma3:4b"],
            checked_at_ms=2,
        )
        guidance = build_ollama_dependency_guidance(install_status=install, model_status=model)
        payload = guidance.to_dict()
        self.assertFalse(payload["ready"])
        self.assertEqual(payload["stage"], "model_missing")
        commands = [str(step["command"]) for step in payload["steps"]]
        self.assertTrue(any("ollama pull gemma3:4b" in cmd for cmd in commands))

    def test_api_endpoint_returns_guidance_payload(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            manager = ConfigManager(config_path)
            config = manager.load()
            config.execution_mode = ExecutionMode.LOCAL
            config.asr_provider.kind = ProviderKind.OLLAMA
            config.asr_provider.model = "qwen2.5:7b"
            config.translation_provider.kind = ProviderKind.OLLAMA
            config.translation_provider.model = "gemma3:4b"
            manager.save(config)

            app = create_app(config_path=config_path)
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(
                    installed=True,
                    version="0.5.7",
                    detail="ok",
                    checked_at_ms=10,
                )
            )
            checker = _StaticChecker(
                OllamaModelAvailability(
                    installed=True,
                    detail="ok",
                    available_models=["qwen2.5:7b"],
                    target_models=["qwen2.5:7b", "gemma3:4b"],
                    missing_models=["gemma3:4b"],
                    checked_at_ms=11,
                )
            )
            app.state.ollama_model_checker = checker
            with TestClient(app) as client:
                response = client.get("/api/local/ollama/guidance")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["execution_mode"], "local")
            self.assertEqual(payload["stage"], "model_missing")
            self.assertEqual(payload["target_models"], ["qwen2.5:7b", "gemma3:4b"])
            self.assertEqual(checker.calls[-1], ["qwen2.5:7b", "gemma3:4b"])


if __name__ == "__main__":
    unittest.main()

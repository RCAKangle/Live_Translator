import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.config import ConfigManager
from services.backend.config.schema import ExecutionMode, ProviderKind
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
        self.calls: list[list[str]] = []

    def check(self, target_models):  # noqa: ANN001
        names = list(target_models)
        self.calls.append(names)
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


class RuntimeModeSwitchTests(unittest.TestCase):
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

    def test_get_runtime_mode_returns_local_readiness_snapshot(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=True, version="0.6.0", detail="ok", checked_at_ms=1)
            )
            checker = _StaticChecker(installed=True, available_models=["qwen2.5:7b"])
            app.state.ollama_model_checker = checker
            with TestClient(app) as client:
                response = client.get("/api/runtime/mode")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["execution_mode"], "api")
            self.assertIn("local_guidance", payload)
            self.assertEqual(payload["local_guidance"]["stage"], "ready")
            self.assertEqual(checker.calls[-1], ["qwen2.5:7b"])

    def test_switch_to_local_mode_when_dependencies_ready(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=True, version="0.6.0", detail="ok", checked_at_ms=1)
            )
            checker = _StaticChecker(installed=True, available_models=["qwen2.5:7b", "gemma3:4b"])
            app.state.ollama_model_checker = checker
            with TestClient(app) as client:
                response = client.post(
                    "/api/runtime/mode",
                    params={"mode": "local", "models": ["qwen2.5:7b", "gemma3:4b"]},
                )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["requested_mode"], "local")
            self.assertEqual(payload["applied_mode"], "local")
            self.assertFalse(payload["fallback_applied"])
            self.assertEqual(payload["target_models"], ["qwen2.5:7b", "gemma3:4b"])
            self.assertEqual(checker.calls[-1], ["qwen2.5:7b", "gemma3:4b"])

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["execution_mode"], "local")
            self.assertEqual(persisted["asr_provider"]["kind"], "ollama")
            self.assertEqual(persisted["asr_provider"]["model"], "qwen2.5:7b")
            self.assertEqual(persisted["translation_provider"]["kind"], "ollama")
            self.assertEqual(persisted["translation_provider"]["model"], "gemma3:4b")
            self.assertEqual(persisted["asr_provider"]["base_url"], "http://127.0.0.1:11434")
            self.assertEqual(persisted["translation_provider"]["base_url"], "http://127.0.0.1:11434")

    def test_switch_to_local_mode_falls_back_to_api_when_dependencies_missing(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=True, version="0.6.0", detail="ok", checked_at_ms=1)
            )
            checker = _StaticChecker(installed=True, available_models=[])
            app.state.ollama_model_checker = checker
            with TestClient(app) as client:
                response = client.post("/api/runtime/mode", params={"mode": "local"})
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["requested_mode"], "local")
            self.assertEqual(payload["applied_mode"], "api")
            self.assertTrue(payload["fallback_applied"])
            self.assertEqual(payload["reason"], "local_dependency_not_ready")
            self.assertEqual(payload["local_guidance"]["stage"], "model_missing")
            self.assertEqual(checker.calls[-1], ["qwen2.5:7b"])

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["execution_mode"], "api")
            self.assertEqual(persisted["asr_provider"]["kind"], "openai_compatible")
            self.assertEqual(persisted["translation_provider"]["kind"], "openai_compatible")

    def test_switch_to_local_mode_can_disable_fallback(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(installed=False, version=None, detail="missing", checked_at_ms=1)
            )
            app.state.ollama_model_checker = _StaticChecker(installed=False, available_models=[], detail="missing")
            with TestClient(app) as client:
                response = client.post(
                    "/api/runtime/mode",
                    params={"mode": "local", "fallback_to_api": "false"},
                )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["applied_mode"], "api")
            self.assertFalse(payload["fallback_applied"])
            self.assertTrue(payload["blocked"])
            self.assertFalse(payload["switched"])

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["execution_mode"], "api")

    def test_switch_to_api_mode_rewrites_provider_kind(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            manager = ConfigManager(config_path)
            config = manager.load()
            config.execution_mode = ExecutionMode.LOCAL
            config.asr_provider.kind = ProviderKind.OLLAMA
            config.translation_provider.kind = ProviderKind.OLLAMA
            config.asr_provider.base_url = "http://127.0.0.1:11434"
            config.translation_provider.base_url = "http://127.0.0.1:11434"
            manager.save(config)

            app = create_app(config_path=config_path)
            with TestClient(app) as client:
                response = client.post("/api/runtime/mode", params={"mode": "api"})
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["requested_mode"], "api")
            self.assertEqual(payload["applied_mode"], "api")
            self.assertFalse(payload["fallback_applied"])

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(persisted["execution_mode"], "api")
            self.assertEqual(persisted["asr_provider"]["kind"], "openai_compatible")
            self.assertEqual(persisted["translation_provider"]["kind"], "openai_compatible")
            self.assertEqual(persisted["asr_provider"]["base_url"], "https://api.openai.com/v1")
            self.assertEqual(persisted["translation_provider"]["base_url"], "https://api.openai.com/v1")

    def test_switch_rejects_invalid_mode(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post("/api/runtime/mode", params={"mode": "invalid"})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

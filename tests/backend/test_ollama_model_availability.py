import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.config import ConfigManager
from services.backend.config.schema import ExecutionMode, ProviderKind
from services.backend.local import OllamaModelAvailability, OllamaModelAvailabilityChecker
from services.backend.local.ollama_detection import CommandOutput


class _FakeRunner:
    def __init__(self, *, mode: str, output: CommandOutput | None = None) -> None:
        self.mode = mode
        self.output = output

    def run(self, command, timeout_seconds):  # noqa: ANN001
        _ = (command, timeout_seconds)
        if self.mode == "missing":
            raise FileNotFoundError("ollama missing")
        if self.output is None:
            raise RuntimeError("output missing")
        return self.output


class _SpyChecker:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def check(self, target_models):  # noqa: ANN001
        names = list(target_models)
        self.calls.append(names)
        missing = [name for name in names if name != "qwen2.5:7b"]
        return OllamaModelAvailability(
            installed=True,
            detail="ok",
            available_models=["qwen2.5:7b"],
            target_models=names,
            missing_models=missing,
            checked_at_ms=1,
        )


class OllamaModelAvailabilityTests(unittest.TestCase):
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

    def test_checker_parses_model_list_and_missing_models(self) -> None:
        output = CommandOutput(
            returncode=0,
            stdout="\n".join(
                [
                    "NAME            ID              SIZE      MODIFIED",
                    "qwen2.5:7b      abc123          4.7 GB    2 hours ago",
                    "llama3.1:8b     def456          5.2 GB    1 hour ago",
                ]
            ),
            stderr="",
        )
        checker = OllamaModelAvailabilityChecker(command_runner=_FakeRunner(mode="ok", output=output))
        status = checker.check(["qwen2.5:7b", "gemma3:4b"])
        self.assertTrue(status.installed)
        self.assertEqual(status.available_models, ["qwen2.5:7b", "llama3.1:8b"])
        self.assertEqual(status.missing_models, ["gemma3:4b"])

    def test_checker_handles_missing_ollama(self) -> None:
        checker = OllamaModelAvailabilityChecker(command_runner=_FakeRunner(mode="missing"))
        status = checker.check(["qwen2.5:7b"])
        self.assertFalse(status.installed)
        self.assertEqual(status.available_models, [])
        self.assertEqual(status.missing_models, ["qwen2.5:7b"])

    def test_api_uses_configured_ollama_models_when_query_absent(self) -> None:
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
            spy = _SpyChecker()
            app.state.ollama_model_checker = spy
            with TestClient(app) as client:
                response = client.get("/api/local/ollama/models")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["execution_mode"], "local")
            self.assertEqual(payload["target_models"], ["qwen2.5:7b", "gemma3:4b"])
            self.assertEqual(payload["missing_models"], ["gemma3:4b"])
            self.assertEqual(spy.calls[-1], ["qwen2.5:7b", "gemma3:4b"])

    def test_api_query_models_override_configured_models(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            spy = _SpyChecker()
            app.state.ollama_model_checker = spy
            with TestClient(app) as client:
                response = client.get(
                    "/api/local/ollama/models",
                    params={"models": ["qwen2.5:7b", "llama3.1:8b"]},
                )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(spy.calls[-1], ["qwen2.5:7b", "llama3.1:8b"])
            self.assertEqual(response.json()["missing_models"], ["llama3.1:8b"])


if __name__ == "__main__":
    unittest.main()

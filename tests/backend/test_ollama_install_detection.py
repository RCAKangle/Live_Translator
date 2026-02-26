import shutil
import subprocess
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.local import OllamaInstallStatus, OllamaInstallationDetector
from services.backend.local.ollama_detection import CommandOutput


class _FakeRunner:
    def __init__(self, mode: str, output: CommandOutput | None = None) -> None:
        self.mode = mode
        self.output = output

    def run(self, command, timeout_seconds):  # noqa: ANN001
        _ = (command, timeout_seconds)
        if self.mode == "missing":
            raise FileNotFoundError("ollama not found")
        if self.mode == "timeout":
            raise subprocess.TimeoutExpired(cmd="ollama --version", timeout=timeout_seconds)
        if self.mode == "oserror":
            raise OSError("access denied")
        if self.output is None:
            raise RuntimeError("output missing")
        return self.output


class _StaticDetector:
    def __init__(self, status: OllamaInstallStatus) -> None:
        self._status = status

    def detect(self) -> OllamaInstallStatus:
        return self._status


class OllamaInstallDetectionTests(unittest.TestCase):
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

    def test_detector_parses_installed_version(self) -> None:
        detector = OllamaInstallationDetector(
            command_runner=_FakeRunner(
                "ok",
                CommandOutput(returncode=0, stdout="ollama version is 0.5.7", stderr=""),
            )
        )
        status = detector.detect()
        self.assertTrue(status.installed)
        self.assertEqual(status.version, "0.5.7")

    def test_detector_handles_missing_installation(self) -> None:
        detector = OllamaInstallationDetector(command_runner=_FakeRunner("missing"))
        status = detector.detect()
        self.assertFalse(status.installed)
        self.assertIsNone(status.version)
        self.assertIn("not found", status.detail)

    def test_detector_handles_timeout_and_command_failure(self) -> None:
        timeout_detector = OllamaInstallationDetector(command_runner=_FakeRunner("timeout"))
        timeout_status = timeout_detector.detect()
        self.assertFalse(timeout_status.installed)
        self.assertIn("timed out", timeout_status.detail)

        failure_detector = OllamaInstallationDetector(
            command_runner=_FakeRunner(
                "ok",
                CommandOutput(returncode=1, stdout="", stderr="error: no such command"),
            )
        )
        failure_status = failure_detector.detect()
        self.assertFalse(failure_status.installed)
        self.assertIn("no such command", failure_status.detail)

    def test_api_endpoint_returns_ollama_detection_payload(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.ollama_detector = _StaticDetector(
                OllamaInstallStatus(
                    installed=True,
                    version="0.5.7",
                    detail="ollama version is 0.5.7",
                    checked_at_ms=123,
                )
            )
            with TestClient(app) as client:
                response = client.get("/api/local/ollama/status")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertTrue(payload["installed"])
            self.assertEqual(payload["version"], "0.5.7")
            self.assertEqual(payload["checked_at_ms"], 123)


if __name__ == "__main__":
    unittest.main()

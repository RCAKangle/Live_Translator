from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


class DesktopShell:
    """Minimal desktop-shell simulator that starts and controls backend."""

    def __init__(
        self,
        *,
        backend_host: str = "127.0.0.1",
        backend_port: int = 18080,
        config_path: Path | None = None,
        startup_timeout_seconds: float = 10.0,
    ) -> None:
        self.backend_host = backend_host
        self.backend_port = backend_port
        self.config_path = (
            Path(config_path) if config_path is not None else Path("runtime/config/app_config.json")
        )
        self.startup_timeout_seconds = startup_timeout_seconds
        self._process: subprocess.Popen[str] | None = None

    @property
    def base_url(self) -> str:
        return f"http://{self.backend_host}:{self.backend_port}"

    def start(self) -> None:
        if self._process is not None and self._process.poll() is None:
            return
        cmd = [
            sys.executable,
            "-m",
            "services.backend.app.run_backend",
            "--host",
            self.backend_host,
            "--port",
            str(self.backend_port),
            "--config",
            str(self.config_path),
        ]
        self._process = subprocess.Popen(
            cmd,
            cwd=Path.cwd(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        self.wait_until_ready()

    def stop(self) -> None:
        if self._process is None:
            return
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait(timeout=5)
        self._process = None

    def wait_until_ready(self) -> None:
        deadline = time.time() + self.startup_timeout_seconds
        while time.time() < deadline:
            try:
                payload = self.health()
                if payload.get("status") == "ok":
                    return
            except Exception:
                time.sleep(0.2)
                continue
        self.stop()
        raise RuntimeError("Backend did not become healthy in time")

    def _request_json(self, endpoint: str, method: str = "GET") -> dict[str, object]:
        request = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Request failed: {endpoint}: {exc}") from exc

    def health(self) -> dict[str, object]:
        return self._request_json("/health", "GET")

    def start_session(self) -> dict[str, object]:
        return self._request_json("/api/session/start", "POST")

    def stop_session(self) -> dict[str, object]:
        return self._request_json("/api/session/stop", "POST")


def run_smoke() -> int:
    shell = DesktopShell()
    try:
        shell.start()
        health = shell.health()
        started = shell.start_session()
        stopped = shell.stop_session()
        print("HEALTH", health)
        print("START", started)
        print("STOP", stopped)
        return 0
    finally:
        shell.stop()


if __name__ == "__main__":
    raise SystemExit(run_smoke())


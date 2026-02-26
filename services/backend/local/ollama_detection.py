from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass
from typing import Protocol, Sequence


@dataclass(frozen=True, slots=True)
class CommandOutput:
    returncode: int
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    def run(self, command: Sequence[str], timeout_seconds: float) -> CommandOutput:
        ...


class SubprocessCommandRunner:
    def run(self, command: Sequence[str], timeout_seconds: float) -> CommandOutput:
        result = subprocess.run(
            list(command),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout_seconds,
        )
        return CommandOutput(
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )


@dataclass(frozen=True, slots=True)
class OllamaInstallStatus:
    installed: bool
    version: str | None
    detail: str
    checked_at_ms: int

    def to_dict(self) -> dict[str, object]:
        return {
            "installed": self.installed,
            "version": self.version,
            "detail": self.detail,
            "checked_at_ms": self.checked_at_ms,
        }


class OllamaInstallationDetector:
    _VERSION_PATTERN = re.compile(r"(\d+\.\d+\.\d+(?:[-+._a-zA-Z0-9]*)?)")

    def __init__(
        self,
        *,
        command_runner: CommandRunner | None = None,
        command_name: str = "ollama",
        timeout_seconds: float = 2.0,
    ) -> None:
        self._command_runner = command_runner or SubprocessCommandRunner()
        self._command_name = command_name
        self._timeout_seconds = timeout_seconds

    def detect(self) -> OllamaInstallStatus:
        checked_at_ms = time.time_ns() // 1_000_000
        try:
            result = self._command_runner.run(
                [self._command_name, "--version"],
                self._timeout_seconds,
            )
        except FileNotFoundError:
            return OllamaInstallStatus(
                installed=False,
                version=None,
                detail="ollama command not found",
                checked_at_ms=checked_at_ms,
            )
        except subprocess.TimeoutExpired:
            return OllamaInstallStatus(
                installed=False,
                version=None,
                detail="ollama --version timed out",
                checked_at_ms=checked_at_ms,
            )
        except OSError as exc:
            return OllamaInstallStatus(
                installed=False,
                version=None,
                detail=f"ollama detection failed: {exc}",
                checked_at_ms=checked_at_ms,
            )

        output = (result.stdout + "\n" + result.stderr).strip()
        if result.returncode != 0:
            return OllamaInstallStatus(
                installed=False,
                version=None,
                detail=output or f"ollama exited with code {result.returncode}",
                checked_at_ms=checked_at_ms,
            )

        version = self._extract_version(output)
        return OllamaInstallStatus(
            installed=True,
            version=version,
            detail=output or "ollama detected",
            checked_at_ms=checked_at_ms,
        )

    @classmethod
    def _extract_version(cls, text: str) -> str | None:
        matched = cls._VERSION_PATTERN.search(text)
        if matched:
            return matched.group(1)
        cleaned = text.strip()
        return cleaned or None

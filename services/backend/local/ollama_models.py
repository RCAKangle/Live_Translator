from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass
from typing import Sequence

from .ollama_detection import CommandOutput, CommandRunner, SubprocessCommandRunner


@dataclass(frozen=True, slots=True)
class OllamaModelAvailability:
    installed: bool
    detail: str
    available_models: list[str]
    target_models: list[str]
    missing_models: list[str]
    checked_at_ms: int

    def to_dict(self) -> dict[str, object]:
        return {
            "installed": self.installed,
            "detail": self.detail,
            "available_models": list(self.available_models),
            "target_models": list(self.target_models),
            "missing_models": list(self.missing_models),
            "all_targets_available": len(self.missing_models) == 0,
            "checked_at_ms": self.checked_at_ms,
        }


class OllamaModelAvailabilityChecker:
    def __init__(
        self,
        *,
        command_runner: CommandRunner | None = None,
        command_name: str = "ollama",
        timeout_seconds: float = 4.0,
    ) -> None:
        self._command_runner = command_runner or SubprocessCommandRunner()
        self._command_name = command_name
        self._timeout_seconds = timeout_seconds

    def check(self, target_models: Sequence[str]) -> OllamaModelAvailability:
        checked_at_ms = time.time_ns() // 1_000_000
        normalized_targets = _normalize_model_names(target_models)
        try:
            result = self._command_runner.run(
                [self._command_name, "list"],
                self._timeout_seconds,
            )
        except FileNotFoundError:
            return OllamaModelAvailability(
                installed=False,
                detail="ollama command not found",
                available_models=[],
                target_models=normalized_targets,
                missing_models=normalized_targets,
                checked_at_ms=checked_at_ms,
            )
        except subprocess.TimeoutExpired:
            return OllamaModelAvailability(
                installed=False,
                detail="ollama list timed out",
                available_models=[],
                target_models=normalized_targets,
                missing_models=normalized_targets,
                checked_at_ms=checked_at_ms,
            )
        except OSError as exc:
            return OllamaModelAvailability(
                installed=False,
                detail=f"ollama list failed: {exc}",
                available_models=[],
                target_models=normalized_targets,
                missing_models=normalized_targets,
                checked_at_ms=checked_at_ms,
            )

        output = (result.stdout + "\n" + result.stderr).strip()
        if result.returncode != 0:
            return OllamaModelAvailability(
                installed=False,
                detail=output or f"ollama list exited with code {result.returncode}",
                available_models=[],
                target_models=normalized_targets,
                missing_models=normalized_targets,
                checked_at_ms=checked_at_ms,
            )

        available_models = _parse_ollama_list_output(result)
        available_set = {name.lower() for name in available_models}
        missing = [name for name in normalized_targets if name.lower() not in available_set]
        return OllamaModelAvailability(
            installed=True,
            detail="ok",
            available_models=available_models,
            target_models=normalized_targets,
            missing_models=missing,
            checked_at_ms=checked_at_ms,
        )


def _normalize_model_names(target_models: Sequence[str]) -> list[str]:
    deduped: list[str] = []
    seen: set[str] = set()
    for raw in target_models:
        normalized = str(raw).strip()
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(normalized)
    return deduped


def _parse_ollama_list_output(result: CommandOutput) -> list[str]:
    lines = result.stdout.splitlines()
    parsed: list[str] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if idx == 0 and "NAME" in stripped.upper():
            continue
        first_cell = stripped.split()[0]
        if first_cell.upper() == "NAME":
            continue
        parsed.append(first_cell)
    return _normalize_model_names(parsed)

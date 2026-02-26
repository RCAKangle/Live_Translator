from __future__ import annotations

import json
from pathlib import Path

from .schema import AppConfig, ConfigError, default_app_config


class ConfigManager:
    """Loads, validates and persists app configuration."""

    def __init__(self, config_path: Path) -> None:
        self._config_path = config_path

    @property
    def config_path(self) -> Path:
        return self._config_path

    def load(self) -> AppConfig:
        if not self._config_path.exists():
            config = default_app_config()
            self.save(config)
            return config

        try:
            content = self._config_path.read_text(encoding="utf-8")
            payload = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Config JSON is invalid: {exc.msg}") from exc
        except OSError as exc:
            raise ConfigError(f"Unable to read config file: {exc}") from exc

        if not isinstance(payload, dict):
            raise ConfigError("Config root must be a JSON object")

        config = AppConfig.from_dict(payload)
        config.validate(strict_runtime=False)
        return config

    def save(self, config: AppConfig) -> None:
        config.validate(strict_runtime=False)
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(config.to_dict(), ensure_ascii=False, indent=2)
        try:
            self._config_path.write_text(serialized + "\n", encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"Unable to write config file: {exc}") from exc

    def validate_runtime_ready(self, config: AppConfig) -> None:
        config.validate(strict_runtime=True)


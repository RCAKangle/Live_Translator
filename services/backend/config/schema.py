from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when config data is invalid or unreadable."""


class ExecutionMode(str, Enum):
    API = "api"
    LOCAL = "local"


class AudioSource(str, Enum):
    SYSTEM_LOOPBACK = "system_loopback"
    APPLICATION = "application"
    BROWSER = "browser"


class ProviderKind(str, Enum):
    OPENAI_COMPATIBLE = "openai_compatible"
    OLLAMA = "ollama"


ALLOWED_SAMPLE_RATES = {16000, 44100, 48000}
ALLOWED_CHANNELS = {1, 2}


@dataclass(slots=True)
class LanguageConfig:
    source_language: str = "auto"
    target_language: str = "zh-CN"
    auto_detect_source: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LanguageConfig":
        return cls(
            source_language=str(data.get("source_language", "auto")),
            target_language=str(data.get("target_language", "zh-CN")),
            auto_detect_source=bool(data.get("auto_detect_source", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_language": self.source_language,
            "target_language": self.target_language,
            "auto_detect_source": self.auto_detect_source,
        }

    def validate(self) -> None:
        if not self.target_language.strip():
            raise ConfigError("languages.target_language must not be empty")
        if self.auto_detect_source and self.source_language != "auto":
            raise ConfigError("languages.source_language must be 'auto' when auto_detect_source=true")
        if not self.auto_detect_source and self.source_language == "auto":
            raise ConfigError(
                "languages.source_language must be explicit when auto_detect_source=false"
            )


@dataclass(slots=True)
class AudioConfig:
    source: AudioSource = AudioSource.SYSTEM_LOOPBACK
    sample_rate: int = 16000
    channels: int = 1

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AudioConfig":
        source = data.get("source", AudioSource.SYSTEM_LOOPBACK.value)
        try:
            source_enum = AudioSource(str(source))
        except ValueError as exc:
            raise ConfigError(f"audio.source must be one of {[v.value for v in AudioSource]}") from exc

        return cls(
            source=source_enum,
            sample_rate=int(data.get("sample_rate", 16000)),
            channels=int(data.get("channels", 1)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source.value,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
        }

    def validate(self) -> None:
        if self.sample_rate not in ALLOWED_SAMPLE_RATES:
            raise ConfigError(
                f"audio.sample_rate must be one of {sorted(ALLOWED_SAMPLE_RATES)}"
            )
        if self.channels not in ALLOWED_CHANNELS:
            raise ConfigError(f"audio.channels must be one of {sorted(ALLOWED_CHANNELS)}")


@dataclass(slots=True)
class ProviderConfig:
    kind: ProviderKind
    model: str
    base_url: str
    api_key: str | None = None
    timeout_seconds: float = 30.0
    retry_attempts: int = 2

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, default_kind: ProviderKind, default_model: str, default_base_url: str) -> "ProviderConfig":
        raw_kind = data.get("kind", default_kind.value)
        try:
            kind = ProviderKind(str(raw_kind))
        except ValueError as exc:
            raise ConfigError(
                f"provider.kind must be one of {[v.value for v in ProviderKind]}"
            ) from exc

        api_key_raw = data.get("api_key")
        api_key = None if api_key_raw is None else str(api_key_raw)
        return cls(
            kind=kind,
            model=str(data.get("model", default_model)),
            base_url=str(data.get("base_url", default_base_url)),
            api_key=api_key,
            timeout_seconds=float(data.get("timeout_seconds", 30.0)),
            retry_attempts=int(data.get("retry_attempts", 2)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "model": self.model,
            "base_url": self.base_url,
            "api_key": self.api_key,
            "timeout_seconds": self.timeout_seconds,
            "retry_attempts": self.retry_attempts,
        }

    def validate(self, *, field_name: str) -> None:
        if not self.model.strip():
            raise ConfigError(f"{field_name}.model must not be empty")
        if not self.base_url.strip():
            raise ConfigError(f"{field_name}.base_url must not be empty")
        if self.timeout_seconds <= 0:
            raise ConfigError(f"{field_name}.timeout_seconds must be > 0")
        if self.retry_attempts < 0:
            raise ConfigError(f"{field_name}.retry_attempts must be >= 0")


@dataclass(slots=True)
class ExportConfig:
    directory: str = "runtime/exports"
    include_timestamps: bool = True
    auto_save: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExportConfig":
        return cls(
            directory=str(data.get("directory", "runtime/exports")),
            include_timestamps=bool(data.get("include_timestamps", True)),
            auto_save=bool(data.get("auto_save", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "directory": self.directory,
            "include_timestamps": self.include_timestamps,
            "auto_save": self.auto_save,
        }

    def validate(self) -> None:
        if not self.directory.strip():
            raise ConfigError("export.directory must not be empty")


@dataclass(slots=True)
class LoggingConfig:
    level: str = "INFO"
    max_bytes: int = 1_048_576
    backup_count: int = 3

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LoggingConfig":
        level = str(data.get("level", "INFO")).strip().upper()
        return cls(
            level=level,
            max_bytes=int(data.get("max_bytes", 1_048_576)),
            backup_count=int(data.get("backup_count", 3)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "max_bytes": self.max_bytes,
            "backup_count": self.backup_count,
        }

    def validate(self) -> None:
        allowed_levels = {"DEBUG", "INFO", "WARNING", "ERROR"}
        if self.level not in allowed_levels:
            raise ConfigError(f"logging.level must be one of {sorted(allowed_levels)}")
        if self.max_bytes <= 0:
            raise ConfigError("logging.max_bytes must be > 0")
        if self.backup_count < 0:
            raise ConfigError("logging.backup_count must be >= 0")


@dataclass(slots=True)
class AppConfig:
    execution_mode: ExecutionMode
    languages: LanguageConfig
    audio: AudioConfig
    asr_provider: ProviderConfig
    translation_provider: ProviderConfig
    export: ExportConfig
    logging: LoggingConfig

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        raw_mode = data.get("execution_mode", ExecutionMode.API.value)
        try:
            execution_mode = ExecutionMode(str(raw_mode))
        except ValueError as exc:
            raise ConfigError(f"execution_mode must be one of {[v.value for v in ExecutionMode]}") from exc

        asr_provider = ProviderConfig.from_dict(
            dict(data.get("asr_provider", {})),
            default_kind=ProviderKind.OPENAI_COMPATIBLE,
            default_model="gpt-4o-mini-transcribe",
            default_base_url="https://api.openai.com/v1",
        )
        translation_provider = ProviderConfig.from_dict(
            dict(data.get("translation_provider", {})),
            default_kind=ProviderKind.OPENAI_COMPATIBLE,
            default_model="gpt-4.1-mini",
            default_base_url="https://api.openai.com/v1",
        )
        return cls(
            execution_mode=execution_mode,
            languages=LanguageConfig.from_dict(dict(data.get("languages", {}))),
            audio=AudioConfig.from_dict(dict(data.get("audio", {}))),
            asr_provider=asr_provider,
            translation_provider=translation_provider,
            export=ExportConfig.from_dict(dict(data.get("export", {}))),
            logging=LoggingConfig.from_dict(dict(data.get("logging", {}))),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_mode": self.execution_mode.value,
            "languages": self.languages.to_dict(),
            "audio": self.audio.to_dict(),
            "asr_provider": self.asr_provider.to_dict(),
            "translation_provider": self.translation_provider.to_dict(),
            "export": self.export.to_dict(),
            "logging": self.logging.to_dict(),
        }

    def validate(self, *, strict_runtime: bool = False) -> None:
        self.languages.validate()
        self.audio.validate()
        self.asr_provider.validate(field_name="asr_provider")
        self.translation_provider.validate(field_name="translation_provider")
        self.export.validate()
        self.logging.validate()

        if strict_runtime and self.execution_mode == ExecutionMode.API:
            for field_name, provider in (
                ("asr_provider", self.asr_provider),
                ("translation_provider", self.translation_provider),
            ):
                if provider.kind != ProviderKind.OPENAI_COMPATIBLE:
                    raise ConfigError(
                        f"{field_name}.kind must be 'openai_compatible' when execution_mode='api'"
                    )
                if not provider.api_key:
                    raise ConfigError(
                        f"{field_name}.api_key is required when execution_mode='api'"
                    )

        if strict_runtime and self.execution_mode == ExecutionMode.LOCAL:
            for field_name, provider in (
                ("asr_provider", self.asr_provider),
                ("translation_provider", self.translation_provider),
            ):
                if provider.kind != ProviderKind.OLLAMA:
                    raise ConfigError(
                        f"{field_name}.kind must be 'ollama' when execution_mode='local'"
                    )

    def export_directory_path(self) -> Path:
        return Path(self.export.directory)


def default_app_config() -> AppConfig:
    return AppConfig(
        execution_mode=ExecutionMode.API,
        languages=LanguageConfig(),
        audio=AudioConfig(),
        asr_provider=ProviderConfig(
            kind=ProviderKind.OPENAI_COMPATIBLE,
            model="gpt-4o-mini-transcribe",
            base_url="https://api.openai.com/v1",
            api_key=None,
            timeout_seconds=30.0,
            retry_attempts=2,
        ),
        translation_provider=ProviderConfig(
            kind=ProviderKind.OPENAI_COMPATIBLE,
            model="gpt-4.1-mini",
            base_url="https://api.openai.com/v1",
            api_key=None,
            timeout_seconds=30.0,
            retry_attempts=2,
        ),
        export=ExportConfig(),
        logging=LoggingConfig(),
    )

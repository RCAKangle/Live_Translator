from __future__ import annotations

import time
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse

from packages.contracts import ContractError, EntryStatus, ErrorCode
from services.backend.audio import AudioInputStatusTracker
from services.backend.config import AppConfig, ConfigManager
from services.backend.config.schema import AudioSource, ExecutionMode, ProviderKind
from services.backend.errors import map_exception_to_user_error
from services.backend.export import SessionJournalTxtExporter
from services.backend.local import (
    OllamaInstallationDetector,
    OllamaModelAvailabilityChecker,
    build_ollama_dependency_guidance,
)
from services.backend.observability import (
    EndToEndLatencyTracker,
    RuntimeStabilityMonitor,
    configure_backend_logging,
    severity_to_log_level,
)
from services.backend.session import SessionRecordJournal, SessionSubtitleBuffer
from services.backend.app.pipeline import SessionPipeline

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_OPENAI_ASR_MODEL = "gpt-4o-mini-transcribe"
DEFAULT_OPENAI_TRANSLATION_MODEL = "gpt-4.1-mini"
DEFAULT_OLLAMA_MODEL = "qwen2.5:7b"


def _default_config_path() -> Path:
    return Path("runtime") / "config" / "app_config.json"


def _runtime_log_dir(config_path: Path) -> Path:
    return config_path.parent.parent / "logs"


def _project_root_from_config_path(config_path: Path) -> Path:
    if len(config_path.parents) >= 3:
        return config_path.parents[2]
    return Path.cwd()


def _runtime_export_dir(config_path: Path, config: AppConfig) -> Path:
    export_dir = config.export_directory_path()
    if export_dir.is_absolute():
        return export_dir
    return (_project_root_from_config_path(config_path) / export_dir).resolve()


def _safe_session_id(session_id: str | None) -> str:
    raw = (session_id or "session").strip()
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in raw)
    return safe or "session"


def _resolve_txt_destination(
    *,
    config_path: Path,
    config: AppConfig,
    session_id: str | None,
    suffix: str,
    output_name: str | None = None,
) -> Path:
    root = _runtime_export_dir(config_path, config) / "txt"
    root.mkdir(parents=True, exist_ok=True)
    if output_name:
        candidate = output_name.strip()
        if not candidate:
            raise ValueError("output_name must not be empty")
        if Path(candidate).name != candidate:
            raise ValueError("output_name must be a file name only")
        if not candidate.lower().endswith(".txt"):
            candidate = candidate + ".txt"
        return root / candidate
    return root / f"{_safe_session_id(session_id)}_{suffix}.txt"


def _resolve_target_ollama_models(config: AppConfig, requested: list[str]) -> list[str]:
    if requested:
        return list(requested)
    target_models: list[str] = []
    for provider in (config.asr_provider, config.translation_provider):
        if provider.kind == ProviderKind.OLLAMA:
            target_models.append(provider.model)
    return target_models


def _normalize_model_names(raw_models: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in raw_models:
        model = str(raw).strip()
        if not model:
            continue
        key = model.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(model)
    return normalized


def _resolve_runtime_local_target_models(config: AppConfig, requested: list[str]) -> list[str]:
    normalized_requested = _normalize_model_names(requested)
    if normalized_requested:
        return normalized_requested
    configured = _normalize_model_names(_resolve_target_ollama_models(config, []))
    if configured:
        return configured
    return [DEFAULT_OLLAMA_MODEL]


def _apply_execution_mode_defaults(
    *,
    config: AppConfig,
    mode: ExecutionMode,
    target_models: list[str] | None = None,
) -> None:
    if mode == ExecutionMode.API:
        config.execution_mode = ExecutionMode.API
        provider_defaults = (
            (config.asr_provider, DEFAULT_OPENAI_ASR_MODEL),
            (config.translation_provider, DEFAULT_OPENAI_TRANSLATION_MODEL),
        )
        for provider, default_model in provider_defaults:
            provider.kind = ProviderKind.OPENAI_COMPATIBLE
            base_url = provider.base_url.strip()
            if (not base_url) or ("127.0.0.1:11434" in base_url) or ("localhost:11434" in base_url):
                provider.base_url = DEFAULT_OPENAI_BASE_URL
            if not provider.model.strip():
                provider.model = default_model
        return

    local_models = _normalize_model_names(target_models or [])
    asr_model = local_models[0] if local_models else DEFAULT_OLLAMA_MODEL
    translation_model = local_models[1] if len(local_models) > 1 else asr_model

    config.execution_mode = ExecutionMode.LOCAL
    provider_defaults = (
        (config.asr_provider, asr_model),
        (config.translation_provider, translation_model),
    )
    for provider, model in provider_defaults:
        provider.kind = ProviderKind.OLLAMA
        base_url = provider.base_url.strip()
        if (not base_url) or ("api.openai.com" in base_url):
            provider.base_url = DEFAULT_OLLAMA_BASE_URL
        provider.model = model
        
    _ensure_ollama_running()


def _ensure_ollama_running() -> None:
    import subprocess
    import platform
    try:
        if platform.system() == "Windows":
            subprocess.Popen(["ollama", "serve"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        else:
            subprocess.Popen(["ollama", "serve"], start_new_session=True)
    except Exception:
        pass


def _mask_api_key(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    if len(normalized) <= 4:
        return "*" * len(normalized)
    return f"{'*' * (len(normalized) - 4)}{normalized[-4:]}"


def _basic_settings_payload(config: AppConfig) -> dict[str, object]:
    return {
        "api_key_configured": bool(config.translation_provider.api_key or config.asr_provider.api_key),
        "api_key_preview": _mask_api_key(config.translation_provider.api_key or config.asr_provider.api_key),
        "source_language": config.languages.source_language,
        "auto_detect_source": config.languages.auto_detect_source,
        "target_language": config.languages.target_language,
        "audio_source": config.audio.source.value,
        "auto_save": config.export.auto_save,
        "include_timestamps": config.export.include_timestamps,
    }


def _onboarding_status_payload(
    *,
    config: AppConfig,
    target_models: list[str],
    local_guidance,
) -> dict[str, object]:
    api_key_configured = bool((config.asr_provider.api_key or "").strip() or (config.translation_provider.api_key or "").strip())
    api_mode_ready = api_key_configured
    local_mode_ready = bool(local_guidance.ready)
    needs_onboarding = not api_mode_ready and not local_mode_ready

    if config.execution_mode == ExecutionMode.LOCAL and local_mode_ready:
        recommended_mode = ExecutionMode.LOCAL.value
    elif config.execution_mode == ExecutionMode.API and api_mode_ready:
        recommended_mode = ExecutionMode.API.value
    elif api_mode_ready:
        recommended_mode = ExecutionMode.API.value
    elif local_mode_ready:
        recommended_mode = ExecutionMode.LOCAL.value
    else:
        recommended_mode = ExecutionMode.API.value

    api_steps: list[dict[str, object]] = []
    if not api_mode_ready:
        api_steps.append(
            {
                "title": "配置 API Key",
                "detail": "在基础设置填写 API Key 并保存后，即可使用 API 模式。",
                "endpoint": "/api/settings/basic",
                "method": "POST",
                "params": {"api_key": "<your_api_key>"},
            }
        )

    return {
        "needs_onboarding": needs_onboarding,
        "recommended_mode": recommended_mode,
        "execution_mode": config.execution_mode.value,
        "api_mode": {
            "ready": api_mode_ready,
            "api_key_configured": api_key_configured,
            "steps": api_steps,
        },
        "local_mode": {
            "ready": local_mode_ready,
            "target_models": target_models,
            "guidance": local_guidance.to_dict(),
        },
        "quick_actions": {
            "get_basic_settings": "/api/settings/basic",
            "switch_runtime_mode": "/api/runtime/mode",
            "get_local_guidance": "/api/local/ollama/guidance",
            "quickstart_api": "/api/onboarding/quickstart/api",
            "quickstart_local": "/api/onboarding/quickstart/local",
        },
    }


def create_app(config_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="Live Translator Backend", version="0.1.0")

    resolved_config_path = Path(config_path) if config_path is not None else _default_config_path()
    manager = ConfigManager(resolved_config_path)
    runtime_config: AppConfig = manager.load()
    logger = configure_backend_logging(
        log_dir=_runtime_log_dir(resolved_config_path),
        level=runtime_config.logging.level,
        max_bytes=runtime_config.logging.max_bytes,
        backup_count=runtime_config.logging.backup_count,
    )

    from fastapi.middleware.cors import CORSMiddleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.config_manager = manager
    app.state.runtime_config = runtime_config
    app.state.session_active = False
    app.state.session_paused = False
    app.state.current_session_id = None
    app.state.audio_status_tracker = AudioInputStatusTracker(
        source=runtime_config.audio.source.value,
        sample_rate=runtime_config.audio.sample_rate,
        channels=runtime_config.audio.channels,
    )
    app.state.subtitle_buffer = SessionSubtitleBuffer()
    app.state.session_record_journal = SessionRecordJournal(
        _runtime_export_dir(resolved_config_path, runtime_config) / "sessions"
    )
    app.state.session_txt_exporter = SessionJournalTxtExporter()
    app.state.ollama_detector = OllamaInstallationDetector()
    app.state.ollama_model_checker = OllamaModelAvailabilityChecker()
    app.state.last_session_id = None
    app.state.last_session_journal_path = None
    app.state.last_session_export_path = None
    app.state.e2e_latency_tracker = EndToEndLatencyTracker()
    app.state.runtime_stability_monitor = RuntimeStabilityMonitor()
    app.state.pipeline = None  # SessionPipeline instance, created per session
    app.state.logger = logger

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = request.headers.get("x-request-id", str(uuid4()))
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = int((time.perf_counter() - start) * 1000)
        logger.info(
            "request_complete",
            extra={
                "event": "request_complete",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        response.headers["x-request-id"] = request_id
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        mapped = map_exception_to_user_error(exc)
        logger.log(
            severity_to_log_level(mapped.severity.value),
            "request_failed",
            extra={
                "event": "request_failed",
                "error_code": mapped.code.value,
                "severity": mapped.severity.value,
                "retriable": mapped.retriable,
                "developer_message": mapped.developer_message,
            },
        )
        return JSONResponse(
            status_code=mapped.http_status,
            content={"error": mapped.to_dict()},
        )

    @app.get("/health")
    def health() -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        return {
            "status": "ok",
            "session_active": bool(app.state.session_active),
            "session_paused": bool(app.state.session_paused),
            "execution_mode": config.execution_mode.value,
            "target_language": config.languages.target_language,
            "config_path": str(manager.config_path),
        }

    @app.get("/api/error/demo")
    def demo_error(kind: str = "internal") -> dict[str, object]:
        if kind == "auth":
            raise ContractError(
                ErrorCode.AUTH_INVALID,
                "invalid api key",
                retriable=False,
            )
        if kind == "validation":
            raise ValueError("invalid request payload")
        if kind == "network":
            raise ContractError(
                ErrorCode.NETWORK_UNAVAILABLE,
                "network disconnected",
                retriable=True,
            )
        if kind == "rate_limit":
            raise ContractError(
                ErrorCode.NETWORK_UNAVAILABLE,
                "asr rate limit reached",
                retriable=True,
                details={"failure_type": "rate_limit", "hint": "ASR rate limit reached. Retry later."},
            )
        raise RuntimeError("unexpected internal failure")

    @app.get("/api/config")
    def get_config() -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        payload = config.to_dict()
        for key in ("asr_provider", "translation_provider"):
            provider = payload.get(key, {})
            if isinstance(provider, dict):
                provider["api_key"] = "***" if provider.get("api_key") else None
        return payload

    @app.get("/api/local/ollama/status")
    def get_ollama_install_status() -> dict[str, object]:
        status = app.state.ollama_detector.detect()
        return status.to_dict()

    @app.get("/api/local/ollama/models")
    def get_ollama_model_availability(models: list[str] = Query(default_factory=list)) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        target_models = _resolve_target_ollama_models(config, models)
        status = app.state.ollama_model_checker.check(target_models)
        payload = status.to_dict()
        payload["execution_mode"] = config.execution_mode.value
        return payload

    @app.get("/api/local/ollama/guidance")
    def get_ollama_dependency_guidance(models: list[str] = Query(default_factory=list)) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        target_models = _resolve_target_ollama_models(config, models)
        install_status = app.state.ollama_detector.detect()
        model_status = app.state.ollama_model_checker.check(target_models)
        guidance = build_ollama_dependency_guidance(
            install_status=install_status,
            model_status=model_status,
        )
        payload = guidance.to_dict()
        payload["execution_mode"] = config.execution_mode.value
        payload["target_models"] = target_models
        return payload

    @app.get("/api/runtime/mode")
    def get_runtime_mode(models: list[str] = Query(default_factory=list)) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        target_models = _resolve_runtime_local_target_models(config, models)
        install_status = app.state.ollama_detector.detect()
        model_status = app.state.ollama_model_checker.check(target_models)
        guidance = build_ollama_dependency_guidance(
            install_status=install_status,
            model_status=model_status,
        )
        return {
            "execution_mode": config.execution_mode.value,
            "asr_provider_kind": config.asr_provider.kind.value,
            "translation_provider_kind": config.translation_provider.kind.value,
            "asr_model": config.asr_provider.model,
            "translation_model": config.translation_provider.model,
            "target_models": target_models,
            "local_ready": guidance.ready,
            "local_stage": guidance.stage,
            "local_message": guidance.message,
            "local_guidance": guidance.to_dict(),
        }

    @app.get("/api/onboarding/status")
    def get_onboarding_status(models: list[str] = Query(default_factory=list)) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        target_models = _resolve_runtime_local_target_models(config, models)
        install_status = app.state.ollama_detector.detect()
        model_status = app.state.ollama_model_checker.check(target_models)
        guidance = build_ollama_dependency_guidance(
            install_status=install_status,
            model_status=model_status,
        )
        return _onboarding_status_payload(
            config=config,
            target_models=target_models,
            local_guidance=guidance,
        )

    @app.post("/api/onboarding/quickstart/api")
    def quickstart_api_mode(api_key: str | None = None, base_url: str | None = None) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        if api_key is not None:
            normalized = api_key.strip()
            if not normalized:
                raise ContractError(
                    ErrorCode.VALIDATION_FAILED,
                    "api_key must not be empty for quickstart",
                    retriable=False,
                )
            config.asr_provider.api_key = normalized
            config.translation_provider.api_key = normalized
        if base_url is not None:
            normalized_url = base_url.strip()
            if normalized_url:
                config.asr_provider.base_url = normalized_url
                config.translation_provider.base_url = normalized_url

        if not (config.asr_provider.api_key and config.translation_provider.api_key):
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "api_key is required for API quickstart",
                retriable=False,
            )

        _apply_execution_mode_defaults(config=config, mode=ExecutionMode.API)
        config.validate(strict_runtime=True)
        app.state.config_manager.save(config)

        target_models = _resolve_runtime_local_target_models(config, [])
        install_status = app.state.ollama_detector.detect()
        model_status = app.state.ollama_model_checker.check(target_models)
        guidance = build_ollama_dependency_guidance(
            install_status=install_status,
            model_status=model_status,
        )
        logger.info(
            "onboarding_quickstart_api_applied",
            extra={
                "event": "onboarding_quickstart_api_applied",
                "execution_mode": config.execution_mode.value,
            },
        )
        payload = _onboarding_status_payload(
            config=config,
            target_models=target_models,
            local_guidance=guidance,
        )
        payload["state"] = "api_quickstart_applied"
        return payload

    @app.post("/api/onboarding/quickstart/local")
    def quickstart_local_mode(
        model: str | None = None,
        fallback_to_api: bool = False,
    ) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        requested_models: list[str] = []
        if model is not None and model.strip():
            requested_models.append(model.strip())
        target_models = _resolve_runtime_local_target_models(config, requested_models)
        install_status = app.state.ollama_detector.detect()
        model_status = app.state.ollama_model_checker.check(target_models)
        guidance = build_ollama_dependency_guidance(
            install_status=install_status,
            model_status=model_status,
        )

        previous_mode = config.execution_mode
        if guidance.ready:
            _apply_execution_mode_defaults(
                config=config,
                mode=ExecutionMode.LOCAL,
                target_models=target_models,
            )
            config.validate(strict_runtime=False)
            app.state.config_manager.save(config)
            payload = _onboarding_status_payload(
                config=config,
                target_models=target_models,
                local_guidance=guidance,
            )
            payload.update(
                {
                    "state": "local_quickstart_applied",
                    "switched": previous_mode != config.execution_mode,
                    "target_models": target_models,
                    "fallback_applied": False,
                }
            )
            logger.info(
                "onboarding_quickstart_local_applied",
                extra={
                    "event": "onboarding_quickstart_local_applied",
                    "execution_mode": config.execution_mode.value,
                    "target_models": target_models,
                },
            )
            return payload

        if fallback_to_api:
            _apply_execution_mode_defaults(config=config, mode=ExecutionMode.API)
            config.validate(strict_runtime=False)
            app.state.config_manager.save(config)
            payload = _onboarding_status_payload(
                config=config,
                target_models=target_models,
                local_guidance=guidance,
            )
            payload.update(
                {
                    "state": "local_quickstart_fallback_api",
                    "switched": previous_mode != config.execution_mode,
                    "target_models": target_models,
                    "fallback_applied": True,
                    "reason": "local_dependency_not_ready",
                }
            )
            logger.warning(
                "onboarding_quickstart_local_fallback",
                extra={
                    "event": "onboarding_quickstart_local_fallback",
                    "execution_mode": config.execution_mode.value,
                    "target_models": target_models,
                    "local_stage": guidance.stage,
                },
            )
            return payload

        payload = _onboarding_status_payload(
            config=config,
            target_models=target_models,
            local_guidance=guidance,
        )
        payload.update(
            {
                "state": "local_quickstart_blocked",
                "switched": False,
                "target_models": target_models,
                "fallback_applied": False,
                "blocked": True,
                "reason": "local_dependency_not_ready",
            }
        )
        logger.warning(
            "onboarding_quickstart_local_blocked",
            extra={
                "event": "onboarding_quickstart_local_blocked",
                "execution_mode": config.execution_mode.value,
                "target_models": target_models,
                "local_stage": guidance.stage,
            },
        )
        return payload

    @app.post("/api/runtime/mode")
    def switch_runtime_mode(
        mode: str,
        fallback_to_api: bool = True,
        models: list[str] = Query(default_factory=list),
    ) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        normalized_mode = mode.strip().lower()
        try:
            requested_mode = ExecutionMode(normalized_mode)
        except ValueError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                f"mode must be one of {[item.value for item in ExecutionMode]}",
                retriable=False,
            ) from exc

        previous_mode = config.execution_mode
        if requested_mode == ExecutionMode.API:
            _apply_execution_mode_defaults(config=config, mode=ExecutionMode.API)
            config.validate(strict_runtime=False)
            app.state.config_manager.save(config)
            switched = previous_mode != config.execution_mode
            logger.info(
                "runtime_mode_switched",
                extra={
                    "event": "runtime_mode_switched",
                    "requested_mode": requested_mode.value,
                    "applied_mode": config.execution_mode.value,
                    "fallback_applied": False,
                    "switched": switched,
                },
            )
            return {
                "requested_mode": requested_mode.value,
                "applied_mode": config.execution_mode.value,
                "execution_mode": config.execution_mode.value,
                "fallback_applied": False,
                "switched": switched,
            }

        target_models = _resolve_runtime_local_target_models(config, models)
        install_status = app.state.ollama_detector.detect()
        model_status = app.state.ollama_model_checker.check(target_models)
        guidance = build_ollama_dependency_guidance(
            install_status=install_status,
            model_status=model_status,
        )

        if guidance.ready:
            _apply_execution_mode_defaults(
                config=config,
                mode=ExecutionMode.LOCAL,
                target_models=target_models,
            )
            config.validate(strict_runtime=False)
            app.state.config_manager.save(config)
            switched = previous_mode != config.execution_mode
            logger.info(
                "runtime_mode_switched",
                extra={
                    "event": "runtime_mode_switched",
                    "requested_mode": requested_mode.value,
                    "applied_mode": config.execution_mode.value,
                    "fallback_applied": False,
                    "switched": switched,
                    "target_models": target_models,
                },
            )
            return {
                "requested_mode": requested_mode.value,
                "applied_mode": config.execution_mode.value,
                "execution_mode": config.execution_mode.value,
                "fallback_applied": False,
                "switched": switched,
                "target_models": target_models,
                "local_guidance": guidance.to_dict(),
            }

        if fallback_to_api:
            _apply_execution_mode_defaults(config=config, mode=ExecutionMode.API)
            config.validate(strict_runtime=False)
            app.state.config_manager.save(config)
            switched = previous_mode != config.execution_mode
            logger.warning(
                "runtime_mode_fallback",
                extra={
                    "event": "runtime_mode_fallback",
                    "requested_mode": requested_mode.value,
                    "applied_mode": config.execution_mode.value,
                    "fallback_applied": True,
                    "switched": switched,
                    "reason": "local_dependency_not_ready",
                    "local_stage": guidance.stage,
                },
            )
            return {
                "requested_mode": requested_mode.value,
                "applied_mode": config.execution_mode.value,
                "execution_mode": config.execution_mode.value,
                "fallback_applied": True,
                "switched": switched,
                "reason": "local_dependency_not_ready",
                "target_models": target_models,
                "local_guidance": guidance.to_dict(),
            }

        logger.warning(
            "runtime_mode_blocked",
            extra={
                "event": "runtime_mode_blocked",
                "requested_mode": requested_mode.value,
                "applied_mode": config.execution_mode.value,
                "fallback_applied": False,
                "reason": "local_dependency_not_ready",
                "local_stage": guidance.stage,
            },
        )
        return {
            "requested_mode": requested_mode.value,
            "applied_mode": config.execution_mode.value,
            "execution_mode": config.execution_mode.value,
            "fallback_applied": False,
            "switched": False,
            "blocked": True,
            "reason": "local_dependency_not_ready",
            "target_models": target_models,
            "local_guidance": guidance.to_dict(),
        }

    @app.get("/api/metrics/e2e-latency")
    def get_e2e_latency_metrics(
        window: int = 200,
        recent_limit: int = 20,
    ) -> dict[str, object]:
        if window <= 0:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "window must be > 0",
                retriable=False,
            )
        if recent_limit < 0:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "recent_limit must be >= 0",
                retriable=False,
            )
        snapshot = app.state.e2e_latency_tracker.snapshot(window=window)
        recent = app.state.e2e_latency_tracker.recent(limit=recent_limit)
        return {
            "metrics": snapshot,
            "recent": recent,
            "session_active": bool(app.state.session_active),
            "session_id": app.state.current_session_id,
        }

    @app.post("/api/metrics/e2e-latency/reset")
    def reset_e2e_latency_metrics() -> dict[str, object]:
        removed = app.state.e2e_latency_tracker.clear()
        logger.info(
            "e2e_latency_reset",
            extra={"event": "e2e_latency_reset", "removed_samples": removed},
        )
        return {"state": "reset", "removed_samples": removed}

    @app.post("/api/metrics/e2e-latency/record")
    def record_e2e_latency_sample(
        audio_input_at_ms: int,
        displayed_at_ms: int | None = None,
        session_id: str | None = None,
        segment_id: str | None = None,
    ) -> dict[str, object]:
        try:
            sample = app.state.e2e_latency_tracker.record(
                audio_input_at_ms=audio_input_at_ms,
                displayed_at_ms=displayed_at_ms,
                session_id=session_id,
                segment_id=segment_id,
            )
        except ValueError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                str(exc),
                retriable=False,
            ) from exc
        return sample.to_dict()

    @app.get("/api/metrics/runtime-stability")
    def get_runtime_stability_metrics(
        thread_delta_limit: int = 4,
        memory_delta_kb_limit: int = 20_480,
    ) -> dict[str, object]:
        try:
            payload = app.state.runtime_stability_monitor.report(
                thread_delta_limit=thread_delta_limit,
                memory_delta_kb_limit=memory_delta_kb_limit,
            )
        except ValueError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                str(exc),
                retriable=False,
            ) from exc
        payload["session_active"] = bool(app.state.session_active)
        payload["session_id"] = app.state.current_session_id
        return payload

    @app.post("/api/metrics/runtime-stability/reset")
    def reset_runtime_stability_baseline() -> dict[str, object]:
        baseline = app.state.runtime_stability_monitor.reset_baseline()
        logger.info(
            "runtime_stability_baseline_reset",
            extra={"event": "runtime_stability_baseline_reset"},
        )
        return {"state": "baseline_reset", "baseline": baseline.to_dict()}

    @app.get("/api/settings/basic")
    def get_basic_settings() -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        return _basic_settings_payload(config)

    @app.post("/api/settings/basic")
    def update_basic_settings(
        source_language: str | None = None,
        auto_detect_source: bool | None = None,
        target_language: str | None = None,
        audio_source: str | None = None,
        auto_save: bool | None = None,
        include_timestamps: bool | None = None,
        api_key: str | None = None,
    ) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        if source_language is not None:
            config.languages.source_language = source_language
        if auto_detect_source is not None:
            config.languages.auto_detect_source = auto_detect_source
        if target_language is not None:
            config.languages.target_language = target_language
        if audio_source is not None:
            try:
                config.audio.source = AudioSource(audio_source)
            except ValueError as exc:
                raise ContractError(
                    ErrorCode.VALIDATION_FAILED,
                    f"audio_source must be one of {[item.value for item in AudioSource]}",
                    retriable=False,
                ) from exc
        if auto_save is not None:
            config.export.auto_save = auto_save
        if include_timestamps is not None:
            config.export.include_timestamps = include_timestamps
        if api_key is not None:
            normalized = api_key.strip()
            persisted_key = normalized if normalized else None
            config.asr_provider.api_key = persisted_key
            config.translation_provider.api_key = persisted_key

        config.validate(strict_runtime=False)
        app.state.config_manager.save(config)
        app.state.audio_status_tracker.set_source(
            config.audio.source.value,
            sample_rate=config.audio.sample_rate,
            channels=config.audio.channels,
        )
        logger.info(
            "basic_settings_updated",
            extra={
                "event": "basic_settings_updated",
                "source_language": config.languages.source_language,
                "auto_detect_source": config.languages.auto_detect_source,
                "target_language": config.languages.target_language,
                "audio_source": config.audio.source.value,
                "auto_save": config.export.auto_save,
                "include_timestamps": config.export.include_timestamps,
                "api_key_updated": api_key is not None,
            },
        )
        return _basic_settings_payload(config)

    @app.get("/api/logging/settings")
    def get_logging_settings() -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        return config.logging.to_dict()

    @app.post("/api/logging/settings")
    def update_logging_settings(
        level: str | None = None,
        max_bytes: int | None = None,
        backup_count: int | None = None,
    ) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        if level is not None:
            config.logging.level = level.strip().upper()
        if max_bytes is not None:
            config.logging.max_bytes = max_bytes
        if backup_count is not None:
            config.logging.backup_count = backup_count

        config.validate(strict_runtime=False)
        app.state.config_manager.save(config)
        new_logger = configure_backend_logging(
            log_dir=_runtime_log_dir(resolved_config_path),
            level=config.logging.level,
            max_bytes=config.logging.max_bytes,
            backup_count=config.logging.backup_count,
        )
        app.state.logger = new_logger
        new_logger.info(
            "logging_settings_updated",
            extra={
                "event": "logging_settings_updated",
                "level": config.logging.level,
                "max_bytes": config.logging.max_bytes,
                "backup_count": config.logging.backup_count,
            },
        )
        return config.logging.to_dict()

    @app.get("/api/asr/language")
    def get_asr_language() -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        return config.languages.to_dict()

    @app.post("/api/asr/language")
    def set_asr_language(
        source_language: str = "auto",
        auto_detect_source: bool = True,
    ) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        config.languages.source_language = source_language
        config.languages.auto_detect_source = auto_detect_source
        config.languages.validate()
        app.state.config_manager.save(config)
        logger.info(
            "asr_language_updated",
            extra={
                "event": "asr_language_updated",
                "source_language": config.languages.source_language,
                "auto_detect_source": config.languages.auto_detect_source,
            },
        )
        return config.languages.to_dict()

    @app.get("/api/translation/language")
    def get_translation_language() -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        return {"target_language": config.languages.target_language}

    @app.post("/api/translation/language")
    def set_translation_language(target_language: str) -> dict[str, object]:
        config: AppConfig = app.state.runtime_config
        config.languages.target_language = target_language
        config.languages.validate()
        app.state.config_manager.save(config)
        logger.info(
            "translation_language_updated",
            extra={
                "event": "translation_language_updated",
                "target_language": config.languages.target_language,
            },
        )
        return {"target_language": config.languages.target_language}

    @app.get("/api/audio/status")
    def get_audio_status() -> dict[str, object]:
        return app.state.audio_status_tracker.snapshot().to_dict()

    @app.get("/api/session/entries")
    def get_session_entries(since_entry_id: int = 0, limit: int = 200) -> dict[str, object]:
        if since_entry_id < 0:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "since_entry_id must be >= 0",
                retriable=False,
            )
        if limit <= 0:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "limit must be > 0",
                retriable=False,
            )
        entries_obj = app.state.subtitle_buffer.list_entries(
            since_entry_id=since_entry_id,
            limit=limit,
        )
        entries = [item.to_dict() for item in entries_obj]
        total_after_since = len(
            app.state.subtitle_buffer.list_entries(
                since_entry_id=since_entry_id,
                limit=None,
            )
        )
        index = app.state.subtitle_buffer.index_snapshot()
        return {
            "entries": entries,
            "count": len(entries),
            "since_entry_id": since_entry_id,
            "limit": limit,
            "has_more": total_after_since > len(entries),
            "index": index,
            "session_active": bool(app.state.session_active),
            "session_paused": bool(app.state.session_paused),
            "session_id": app.state.current_session_id,
        }

    @app.post("/api/session/entries/mock")
    def append_mock_session_entry(
        source_text: str,
        translated_text: str = "",
        status: str = EntryStatus.TRANSLATED.value,
        audio_input_at_ms: int | None = None,
    ) -> dict[str, object]:
        if not app.state.session_active:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "session must be started before appending subtitle entries",
                retriable=False,
            )
        source = source_text.strip()
        if not source:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "source_text must not be empty",
                retriable=False,
            )
        try:
            status_value = EntryStatus(status.strip())
        except ValueError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "status must be one of recognizing/recognized/translating/translated/failed",
                retriable=False,
            ) from exc
        translated = translated_text.strip()
        if status_value == EntryStatus.TRANSLATED and not translated:
            translated = source
        entry = app.state.subtitle_buffer.append(
            source_text=source,
            translated_text=translated,
            status=status_value,
        )
        try:
            app.state.session_record_journal.append_entry(entry)
        except OSError as exc:
            raise ContractError(
                ErrorCode.EXPORT_FAILED,
                f"unable to persist session entry: {exc}",
                retriable=True,
            ) from exc
        payload = entry.to_dict()
        if status_value == EntryStatus.TRANSLATED:
            try:
                sample = app.state.e2e_latency_tracker.record(
                    audio_input_at_ms=audio_input_at_ms if audio_input_at_ms is not None else entry.created_at_ms,
                    displayed_at_ms=entry.created_at_ms,
                    session_id=app.state.current_session_id,
                    segment_id=str(entry.entry_id),
                )
            except ValueError as exc:
                raise ContractError(
                    ErrorCode.VALIDATION_FAILED,
                    str(exc),
                    retriable=False,
                ) from exc
            payload["e2e_latency_ms"] = sample.latency_ms
        return payload

    @app.post("/api/session/export/txt")
    def export_session_txt(
        session_id: str | None = None,
        output_name: str | None = None,
    ) -> dict[str, object]:
        active_session_id, active_journal_path = app.state.session_record_journal.active_session()
        candidates: list[tuple[str, Path]] = []
        if active_session_id is not None and active_journal_path is not None:
            candidates.append((active_session_id, active_journal_path))
        if app.state.last_session_id is not None and app.state.last_session_journal_path is not None:
            candidates.append((app.state.last_session_id, Path(app.state.last_session_journal_path)))

        selected: tuple[str, Path] | None = None
        if session_id is not None:
            expected = session_id.strip()
            for candidate in candidates:
                if candidate[0] == expected:
                    selected = candidate
                    break
            if selected is None:
                raise ContractError(
                    ErrorCode.VALIDATION_FAILED,
                    "session_id not found for export",
                    retriable=False,
                )
        else:
            selected = candidates[0] if candidates else None

        if selected is None:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "no session journal available for export",
                retriable=False,
            )

        config: AppConfig = app.state.runtime_config
        try:
            destination = _resolve_txt_destination(
                config_path=resolved_config_path,
                config=config,
                session_id=selected[0],
                suffix="manual",
                output_name=output_name,
            )
        except ValueError as exc:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                str(exc),
                retriable=False,
            ) from exc

        try:
            output_path = app.state.session_txt_exporter.export_from_journal(
                journal_path=selected[1],
                destination=destination,
                include_timestamps=config.export.include_timestamps,
            )
        except (OSError, ValueError, TypeError) as exc:
            raise ContractError(
                ErrorCode.EXPORT_FAILED,
                f"unable to export txt: {exc}",
                retriable=True,
            ) from exc

        app.state.last_session_export_path = str(output_path)
        logger.info(
            "session_txt_exported",
            extra={
                "event": "session_txt_exported",
                "session_id": selected[0],
                "journal_path": str(selected[1]),
                "output_path": str(output_path),
            },
        )
        return {
            "state": "exported",
            "session_id": selected[0],
            "journal_path": str(selected[1]),
            "output_path": str(output_path),
            "auto_export": False,
        }

    @app.post("/api/session/start")
    def start_session() -> dict[str, object]:
        if app.state.session_active:
            if app.state.session_paused:
                app.state.session_paused = False
                if app.state.pipeline is not None:
                    app.state.pipeline.resume()
                else:
                    app.state.audio_status_tracker.set_capturing(True)
                logger.info(
                    "session_resumed",
                    extra={"event": "session_resumed", "session_id": app.state.current_session_id},
                )
                return {
                    "state": "running",
                    "running": True,
                    "paused": False,
                    "session_id": app.state.current_session_id,
                    "message": "resumed",
                }
            return {
                "state": "running",
                "running": True,
                "paused": False,
                "session_id": app.state.current_session_id,
                "message": "already_running",
            }
        app.state.session_active = True
        app.state.session_paused = False
        app.state.current_session_id = str(uuid4())
        app.state.subtitle_buffer.clear()
        try:
            journal_path = app.state.session_record_journal.start_session(app.state.current_session_id)
        except (OSError, ValueError) as exc:
            app.state.session_active = False
            app.state.current_session_id = None
            raise ContractError(
                ErrorCode.EXPORT_FAILED,
                f"unable to initialize session journal: {exc}",
                retriable=True,
            ) from exc

        # Launch the audio capture → ASR → translation pipeline
        pipeline = SessionPipeline(
            session_id=app.state.current_session_id,
            config=app.state.runtime_config,
            subtitle_buffer=app.state.subtitle_buffer,
            audio_status_tracker=app.state.audio_status_tracker,
            session_journal=app.state.session_record_journal,
            logger=logger,
        )
        try:
            pipeline.start()
        except Exception as exc:
            app.state.session_active = False
            app.state.current_session_id = None
            app.state.audio_status_tracker.set_capturing(False)
            raise ContractError(
                ErrorCode.AUDIO_DEVICE_UNAVAILABLE,
                f"unable to start audio capture pipeline: {exc}",
                retriable=True,
            ) from exc
        app.state.pipeline = pipeline

        logger.info(
            "session_started",
            extra={"event": "session_started", "session_id": app.state.current_session_id},
        )
        return {
            "state": "running",
            "running": True,
            "paused": False,
            "session_id": app.state.current_session_id,
            "journal_path": str(journal_path),
            "message": "started",
        }

    @app.post("/api/session/pause")
    def pause_session() -> dict[str, object]:
        if not app.state.session_active:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "session must be started before pausing",
                retriable=False,
            )
        if app.state.session_paused:
            return {
                "state": "paused",
                "running": False,
                "paused": True,
                "session_id": app.state.current_session_id,
                "message": "already_paused",
            }
        app.state.session_paused = True
        if app.state.pipeline is not None:
            app.state.pipeline.pause()
        else:
            app.state.audio_status_tracker.set_capturing(False)
        logger.info(
            "session_paused",
            extra={"event": "session_paused", "session_id": app.state.current_session_id},
        )
        return {
            "state": "paused",
            "running": False,
            "paused": True,
            "session_id": app.state.current_session_id,
            "message": "paused",
        }

    @app.post("/api/session/clear")
    def clear_session_entries() -> dict[str, object]:
        cleared_count = len(app.state.subtitle_buffer.list_entries())
        app.state.subtitle_buffer.clear()
        logger.info(
            "session_cleared",
            extra={
                "event": "session_cleared",
                "session_id": app.state.current_session_id,
                "cleared_count": cleared_count,
            },
        )
        return {
            "state": "cleared",
            "running": bool(app.state.session_active and not app.state.session_paused),
            "paused": bool(app.state.session_paused),
            "session_id": app.state.current_session_id,
            "cleared_count": cleared_count,
            "message": "cleared",
        }

    @app.post("/api/session/stop")
    def stop_session() -> dict[str, object]:
        session_id = app.state.current_session_id

        # Stop the capture/transcription/translation pipeline
        if app.state.pipeline is not None:
            app.state.pipeline.stop()
            app.state.pipeline = None

        try:
            journal_path, journal_entries = app.state.session_record_journal.close_session()
        except OSError as exc:
            raise ContractError(
                ErrorCode.EXPORT_FAILED,
                f"unable to close session journal: {exc}",
                retriable=True,
            ) from exc
        app.state.session_active = False
        app.state.session_paused = False
        app.state.current_session_id = None
        app.state.audio_status_tracker.set_capturing(False)
        app.state.last_session_id = session_id
        app.state.last_session_journal_path = str(journal_path) if journal_path is not None else None
        auto_export_path: Path | None = None
        config: AppConfig = app.state.runtime_config
        if (
            session_id is not None
            and journal_path is not None
            and config.export.auto_save
        ):
            try:
                destination = _resolve_txt_destination(
                    config_path=resolved_config_path,
                    config=config,
                    session_id=session_id,
                    suffix="auto",
                )
                auto_export_path = app.state.session_txt_exporter.export_from_journal(
                    journal_path=journal_path,
                    destination=destination,
                    include_timestamps=config.export.include_timestamps,
                )
                app.state.last_session_export_path = str(auto_export_path)
            except (OSError, ValueError, TypeError) as exc:
                raise ContractError(
                    ErrorCode.EXPORT_FAILED,
                    f"unable to auto export txt: {exc}",
                    retriable=True,
                ) from exc
        logger.info(
            "session_stopped",
            extra={"event": "session_stopped", "session_id": session_id},
        )
        return {
            "state": "stopped",
            "running": False,
            "paused": False,
            "session_id": session_id,
            "journal_path": str(journal_path) if journal_path is not None else None,
            "journal_entries": journal_entries,
            "auto_export_path": str(auto_export_path) if auto_export_path is not None else None,
            "message": "stopped",
        }

    @app.get("/ui", response_class=HTMLResponse)
    def ui() -> str:
        return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Live Translator - Skeleton</title>
    <style>
      body { font-family: Segoe UI, Arial, sans-serif; padding: 24px; max-width: 980px; margin: auto; }
      h1 { margin-bottom: 8px; }
      .row { display: flex; gap: 12px; margin-bottom: 12px; }
      .status-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
      .status-item { background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 6px; padding: 8px; }
      .status-label { color: #57606a; font-size: 12px; margin-bottom: 4px; }
      .status-value { font-family: Consolas, Menlo, monospace; font-size: 13px; }
      button { padding: 8px 12px; border: 1px solid #999; background: #f4f4f4; cursor: pointer; }
      pre { background: #111; color: #eee; padding: 12px; border-radius: 6px; min-height: 88px; overflow: auto; }
      .subtitle-wrap { margin-top: 16px; }
      .subtitle-head { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; font-weight: 600; margin-bottom: 8px; }
      .subtitle-feed { border: 1px solid #d0d7de; border-radius: 6px; background: #fff; max-height: 220px; overflow: auto; }
      .subtitle-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 8px 10px; border-top: 1px solid #f0f0f0; }
      .subtitle-row:first-child { border-top: 0; }
      .subtitle-cell { font-size: 13px; line-height: 1.35; word-break: break-word; }
      .status-chip { display: inline-block; font-size: 11px; font-weight: 600; padding: 2px 6px; border-radius: 999px; margin-bottom: 4px; }
      .status-recognizing { background: #fff4ce; color: #8a6d00; }
      .status-recognized { background: #ddeeff; color: #003a75; }
      .status-translating { background: #fde7f3; color: #7a1b5d; }
      .status-translated { background: #e6f4ea; color: #1e6b34; }
      .status-failed { background: #fdecea; color: #8a1c1c; }
      .onboarding-wrap { margin-top: 16px; border: 1px solid #c8e1ff; border-radius: 8px; padding: 12px; background: #f4f9ff; }
      .onboarding-title { margin: 0 0 8px 0; font-size: 15px; }
      .onboarding-summary { font-size: 13px; color: #334155; margin-bottom: 10px; }
      .onboarding-actions { display: flex; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
      .onboarding-model-input { min-width: 180px; padding: 7px 8px; border: 1px solid #d0d7de; border-radius: 6px; font-size: 13px; }
      .onboarding-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
      .onboarding-card { border: 1px solid #d0d7de; border-radius: 6px; background: #fff; padding: 8px; }
      .onboarding-label { font-size: 12px; color: #57606a; margin-bottom: 4px; }
      .onboarding-content { font-size: 12px; color: #1f2937; line-height: 1.4; white-space: pre-wrap; }
      .settings-wrap { margin-top: 16px; border: 1px solid #d0d7de; border-radius: 6px; padding: 12px; background: #fcfcfd; }
      .settings-title { margin: 0 0 10px 0; font-size: 15px; }
      .settings-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px 12px; }
      .settings-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: #57606a; }
      .settings-input { padding: 7px 8px; border: 1px solid #d0d7de; border-radius: 6px; font-size: 13px; }
      .settings-inline { display: flex; align-items: center; gap: 8px; margin-top: 6px; }
      .settings-hint { font-size: 12px; color: #57606a; min-height: 16px; margin-top: 8px; }
      @media (max-width: 760px) {
        .onboarding-grid { grid-template-columns: 1fr; }
        .settings-grid { grid-template-columns: 1fr; }
      }
    </style>
  </head>
  <body>
    <h1>Live Translator Skeleton</h1>
    <p>Minimal runnable vertical slice for Stage 5.</p>
    <div class="row">
      <button id="startBtn">Start Session</button>
      <button id="pauseBtn">Pause Session</button>
      <button id="stopBtn">Stop Session</button>
      <button id="clearBtn">Clear Screen</button>
      <button id="exportBtn">Export TXT</button>
      <button id="healthBtn">Check Health</button>
      <button id="mockLineBtn">Add Mock Line</button>
    </div>
    <div class="status-grid">
      <div class="status-item">
        <div class="status-label">Audio Source</div>
        <div class="status-value" id="statusSource">-</div>
      </div>
      <div class="status-item">
        <div class="status-label">Capturing</div>
        <div class="status-value" id="statusCapturing">-</div>
      </div>
      <div class="status-item">
        <div class="status-label">Activity Level</div>
        <div class="status-value" id="statusActivity">-</div>
      </div>
      <div class="status-item">
        <div class="status-label">Peak Level</div>
        <div class="status-value" id="statusPeak">-</div>
      </div>
    </div>
    <div id="onboardingWrap" class="onboarding-wrap" hidden>
      <h2 class="onboarding-title">Quick Start Guide</h2>
      <div id="onboardingSummary" class="onboarding-summary">-</div>
      <div class="onboarding-actions">
        <input id="onboardingLocalModelInput" class="onboarding-model-input" type="text" value="qwen2.5:7b" />
        <button id="onboardingRefreshBtn">Refresh Guidance</button>
        <button id="onboardingApplyApiBtn">Switch To API Mode</button>
        <button id="onboardingQuickApiBtn">Quick Setup API</button>
        <button id="onboardingQuickLocalBtn">Quick Setup Local</button>
      </div>
      <div class="onboarding-grid">
        <div class="onboarding-card">
          <div class="onboarding-label">API Mode</div>
          <div id="onboardingApiContent" class="onboarding-content">-</div>
        </div>
        <div class="onboarding-card">
          <div class="onboarding-label">Local Mode (Ollama)</div>
          <div id="onboardingLocalContent" class="onboarding-content">-</div>
        </div>
      </div>
    </div>
    <div class="settings-wrap">
      <h2 class="settings-title">Basic Settings</h2>
      <div class="settings-grid">
        <label class="settings-field">
          API Key
          <input id="apiKeyInput" class="settings-input" type="password" placeholder="leave empty to keep existing key" />
        </label>
        <label class="settings-field">
          Target Language
          <select id="targetLanguageSelect" class="settings-input">
            <option value="zh-CN">zh-CN</option>
            <option value="en">en</option>
            <option value="ja">ja</option>
            <option value="ko">ko</option>
          </select>
        </label>
        <label class="settings-field">
          Source Language
          <select id="sourceLanguageSelect" class="settings-input">
            <option value="auto">auto</option>
            <option value="en">en</option>
            <option value="zh-CN">zh-CN</option>
            <option value="ja">ja</option>
          </select>
        </label>
        <label class="settings-field">
          Audio Source
          <select id="audioSourceSelect" class="settings-input">
            <option value="system_loopback">system_loopback</option>
            <option value="application">application</option>
            <option value="browser">browser</option>
          </select>
        </label>
      </div>
      <div class="settings-inline">
        <label><input id="autoDetectSourceToggle" type="checkbox" checked /> Auto Detect Source Language</label>
        <label><input id="autoSaveToggle" type="checkbox" checked /> Auto Save on Session End</label>
        <label><input id="includeTimestampsToggle" type="checkbox" checked /> Include Timestamps In Export</label>
        <button id="saveSettingsBtn">Save Settings</button>
      </div>
      <div id="settingsHint" class="settings-hint">-</div>
    </div>
    <div class="subtitle-wrap">
      <div class="subtitle-head">
        <div>Original</div>
        <div>Translation</div>
      </div>
      <div id="subtitleFeed" class="subtitle-feed"></div>
    </div>
    <pre id="output"></pre>
    <script>
      const output = document.getElementById('output');
      const statusSource = document.getElementById('statusSource');
      const statusCapturing = document.getElementById('statusCapturing');
      const statusActivity = document.getElementById('statusActivity');
      const statusPeak = document.getElementById('statusPeak');
      const subtitleFeed = document.getElementById('subtitleFeed');
      const apiKeyInput = document.getElementById('apiKeyInput');
      const targetLanguageSelect = document.getElementById('targetLanguageSelect');
      const sourceLanguageSelect = document.getElementById('sourceLanguageSelect');
      const audioSourceSelect = document.getElementById('audioSourceSelect');
      const autoDetectSourceToggle = document.getElementById('autoDetectSourceToggle');
      const autoSaveToggle = document.getElementById('autoSaveToggle');
      const includeTimestampsToggle = document.getElementById('includeTimestampsToggle');
      const settingsHint = document.getElementById('settingsHint');
      const onboardingWrap = document.getElementById('onboardingWrap');
      const onboardingSummary = document.getElementById('onboardingSummary');
      const onboardingApiContent = document.getElementById('onboardingApiContent');
      const onboardingLocalContent = document.getElementById('onboardingLocalContent');
      const onboardingLocalModelInput = document.getElementById('onboardingLocalModelInput');
      const statusLabelMap = {
        recognizing: 'Recognizing',
        recognized: 'Recognized',
        translating: 'Translating',
        translated: 'Translated',
        failed: 'Failed'
      };

      function escapeHtml(value) {
        return String(value)
          .replaceAll('&', '&amp;')
          .replaceAll('<', '&lt;')
          .replaceAll('>', '&gt;')
          .replaceAll('"', '&quot;')
          .replaceAll("'", '&#39;');
      }

      async function call(endpoint, method = 'GET') {
        const resp = await fetch(endpoint, { method });
        const data = await resp.json();
        output.textContent = JSON.stringify(data, null, 2);
        if (endpoint.includes('/api/session/')) {
          refreshAudioStatus();
          refreshSubtitleFeed();
        }
        if (endpoint.includes('/api/settings/basic')) {
          refreshAudioStatus();
          refreshBasicSettings();
          refreshOnboardingGuide();
        }
        if (endpoint.includes('/api/runtime/mode')) {
          refreshOnboardingGuide();
        }
        if (endpoint.includes('/api/onboarding/')) {
          refreshBasicSettings();
          refreshOnboardingGuide();
        }
      }

      async function refreshAudioStatus() {
        const resp = await fetch('/api/audio/status');
        const data = await resp.json();
        statusSource.textContent = String(data.source);
        statusCapturing.textContent = data.capturing ? 'true' : 'false';
        statusActivity.textContent = Number(data.activity_level).toFixed(3);
        statusPeak.textContent = Number(data.peak_level).toFixed(3);
      }

      async function refreshSubtitleFeed() {
        const shouldStick = subtitleFeed.scrollTop + subtitleFeed.clientHeight >= subtitleFeed.scrollHeight - 16;
        const resp = await fetch('/api/session/entries');
        const data = await resp.json();
        const rows = Array.isArray(data.entries) ? data.entries : [];
        subtitleFeed.innerHTML = rows.map((item) => (
          `<div class="subtitle-row">` +
          `<div class="subtitle-cell">` +
          `<div class="status-chip status-${escapeHtml(item.status || 'translated')}">${escapeHtml(statusLabelMap[item.status] || item.status || 'Unknown')}</div>` +
          `<div>${escapeHtml(item.source_text || '')}</div>` +
          `</div>` +
          `<div class="subtitle-cell">${escapeHtml(item.translated_text || '')}</div>` +
          `</div>`
        )).join('');
        if (shouldStick) {
          subtitleFeed.scrollTop = subtitleFeed.scrollHeight;
        }
      }

      async function refreshBasicSettings() {
        const resp = await fetch('/api/settings/basic');
        const data = await resp.json();
        targetLanguageSelect.value = String(data.target_language || 'zh-CN');
        sourceLanguageSelect.value = String(data.source_language || 'auto');
        audioSourceSelect.value = String(data.audio_source || 'system_loopback');
        autoDetectSourceToggle.checked = Boolean(data.auto_detect_source);
        autoSaveToggle.checked = Boolean(data.auto_save);
        includeTimestampsToggle.checked = Boolean(data.include_timestamps);
        settingsHint.textContent = data.api_key_configured
          ? `API key configured: ${data.api_key_preview || '***'}`
          : 'API key not configured';
      }

      function formatStep(step) {
        const parts = [step.title || 'step'];
        if (step.command) {
          parts.push(`command: ${step.command}`);
        }
        if (step.url) {
          parts.push(`url: ${step.url}`);
        }
        return parts.join(' | ');
      }

      async function refreshOnboardingGuide() {
        const resp = await fetch('/api/onboarding/status');
        const data = await resp.json();
        const apiReady = Boolean(data.api_mode && data.api_mode.ready);
        const localReady = Boolean(data.local_mode && data.local_mode.ready);
        const needs = Boolean(data.needs_onboarding);

        onboardingWrap.hidden = false;
        onboardingSummary.textContent = needs
          ? `Onboarding required. Recommended mode: ${data.recommended_mode}`
          : `Runtime ready. Recommended mode: ${data.recommended_mode}`;

        const apiSteps = Array.isArray(data.api_mode && data.api_mode.steps) ? data.api_mode.steps : [];
        onboardingApiContent.textContent = apiReady
          ? 'API mode is ready.'
          : `API mode not ready.\n` + apiSteps.map(formatStep).join('\n');

        const localGuidance = data.local_mode && data.local_mode.guidance ? data.local_mode.guidance : {};
        const localSteps = Array.isArray(localGuidance.steps) ? localGuidance.steps : [];
        onboardingLocalContent.textContent = localReady
          ? 'Local mode is ready.'
          : `${localGuidance.message || 'Local mode not ready.'}\n` + localSteps.map(formatStep).join('\n');
      }

      async function switchToApiMode() {
        await call('/api/runtime/mode?mode=api', 'POST');
        refreshOnboardingGuide();
      }

      async function quickstartApiMode() {
        const rawApiKey = apiKeyInput.value.trim();
        const params = new URLSearchParams();
        if (rawApiKey) {
          params.set('api_key', rawApiKey);
        }
        const endpoint = params.toString()
          ? `/api/onboarding/quickstart/api?${params.toString()}`
          : '/api/onboarding/quickstart/api';
        await call(endpoint, 'POST');
        apiKeyInput.value = '';
      }

      async function quickstartLocalMode() {
        const model = onboardingLocalModelInput.value.trim();
        const params = new URLSearchParams();
        if (model) {
          params.set('model', model);
        }
        params.set('fallback_to_api', 'false');
        await call(`/api/onboarding/quickstart/local?${params.toString()}`, 'POST');
      }

      async function saveBasicSettings() {
        const params = new URLSearchParams();
        params.set('target_language', targetLanguageSelect.value);
        params.set('source_language', sourceLanguageSelect.value);
        params.set('audio_source', audioSourceSelect.value);
        params.set('auto_detect_source', autoDetectSourceToggle.checked ? 'true' : 'false');
        params.set('auto_save', autoSaveToggle.checked ? 'true' : 'false');
        params.set('include_timestamps', includeTimestampsToggle.checked ? 'true' : 'false');
        const rawApiKey = apiKeyInput.value.trim();
        if (rawApiKey) {
          params.set('api_key', rawApiKey);
        }
        await call(`/api/settings/basic?${params.toString()}`, 'POST');
        apiKeyInput.value = '';
      }

      async function addMockLine() {
        const now = new Date().toLocaleTimeString();
        const source = encodeURIComponent(`mock source @ ${now}`);
        const translated = encodeURIComponent(`mock translation @ ${now}`);
        await call(`/api/session/entries/mock?source_text=${source}&translated_text=${translated}`, 'POST');
        refreshSubtitleFeed();
      }

      document.getElementById('startBtn').addEventListener('click', () => call('/api/session/start', 'POST'));
      document.getElementById('pauseBtn').addEventListener('click', () => call('/api/session/pause', 'POST'));
      document.getElementById('stopBtn').addEventListener('click', () => call('/api/session/stop', 'POST'));
      document.getElementById('clearBtn').addEventListener('click', () => call('/api/session/clear', 'POST'));
      document.getElementById('exportBtn').addEventListener('click', () => call('/api/session/export/txt', 'POST'));
      document.getElementById('healthBtn').addEventListener('click', () => call('/health', 'GET'));
      document.getElementById('mockLineBtn').addEventListener('click', () => addMockLine());
      document.getElementById('saveSettingsBtn').addEventListener('click', () => saveBasicSettings());
      document.getElementById('onboardingRefreshBtn').addEventListener('click', () => refreshOnboardingGuide());
      document.getElementById('onboardingApplyApiBtn').addEventListener('click', () => switchToApiMode());
      document.getElementById('onboardingQuickApiBtn').addEventListener('click', () => quickstartApiMode());
      document.getElementById('onboardingQuickLocalBtn').addEventListener('click', () => quickstartLocalMode());
      refreshAudioStatus();
      refreshBasicSettings();
      refreshSubtitleFeed();
      refreshOnboardingGuide();
      setInterval(refreshAudioStatus, 1000);
      setInterval(refreshSubtitleFeed, 1000);
      setInterval(refreshOnboardingGuide, 3000);
    </script>
  </body>
</html>"""

    return app

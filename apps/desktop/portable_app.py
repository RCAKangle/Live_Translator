from __future__ import annotations

import argparse
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from services.backend.app.main import create_app


def resolve_app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resolve_runtime_root(app_root: Path, runtime_root_arg: str | None) -> Path:
    if runtime_root_arg is None or not runtime_root_arg.strip():
        return app_root / "runtime"
    candidate = Path(runtime_root_arg)
    if candidate.is_absolute():
        return candidate
    return app_root / candidate


def resolve_config_path(app_root: Path, runtime_root: Path, config_arg: str | None) -> Path:
    if config_arg is None or not config_arg.strip():
        return runtime_root / "config" / "app_config.json"
    candidate = Path(config_arg)
    if candidate.is_absolute():
        return candidate
    return app_root / candidate


def ensure_runtime_layout(runtime_root: Path) -> None:
    required_dirs = (
        runtime_root / "config",
        runtime_root / "logs",
        runtime_root / "exports" / "txt",
        runtime_root / "exports" / "sessions",
    )
    for directory in required_dirs:
        directory.mkdir(parents=True, exist_ok=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Live Translator desktop portable launcher.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind backend.")
    parser.add_argument("--port", type=int, default=18080, help="Port to bind backend.")
    parser.add_argument(
        "--runtime-root",
        default="",
        help="Runtime root path that stores config/logs/exports. Relative path is based on app root.",
    )
    parser.add_argument("--config", default="", help="Config path, relative to app root when not absolute.")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser.")
    parser.add_argument("--open-delay-seconds", type=float, default=1.2, help="Delay before opening browser.")
    return parser.parse_args()


def _open_browser_later(url: str, delay_seconds: float) -> None:
    if delay_seconds > 0:
        time.sleep(delay_seconds)
    try:
        webbrowser.open(url, new=1)
    except Exception:
        return


def main() -> None:
    args = parse_args()
    app_root = resolve_app_root()
    runtime_root = resolve_runtime_root(app_root, args.runtime_root)
    ensure_runtime_layout(runtime_root)
    os.chdir(app_root)

    config_path = resolve_config_path(app_root, runtime_root, args.config)
    app = create_app(config_path=config_path)

    if not args.no_browser:
        browser_url = f"http://{args.host}:{args.port}/ui"
        thread = threading.Thread(
            target=_open_browser_later,
            args=(browser_url, args.open_delay_seconds),
            daemon=True,
        )
        thread.start()

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

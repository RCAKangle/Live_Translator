from __future__ import annotations

import argparse
import os
import sys
import shutil
from pathlib import Path

import uvicorn

from services.backend.app.main import create_app

def is_frozen() -> bool:
    return getattr(sys, "frozen", False)

def get_base_dir() -> Path:
    if is_frozen():
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]

def resolve_runtime_root() -> Path:
    if is_frozen():
        appdata = os.getenv("APPDATA")
        if appdata:
            return Path(appdata) / "LiveTranslator" / "runtime"
        else:
            return Path.home() / ".live_translator" / "runtime"
    return get_base_dir() / "runtime"

def ensure_runtime_layout(runtime_root: Path) -> None:
    required_dirs = (
        runtime_root / "config",
        runtime_root / "logs",
        runtime_root / "exports" / "txt",
        runtime_root / "exports" / "sessions",
    )
    for directory in required_dirs:
        directory.mkdir(parents=True, exist_ok=True)
        
    config_file = runtime_root / "config" / "app_config.json"
    if not config_file.exists() and is_frozen():
        bundled_config = get_base_dir() / "runtime" / "config" / "app_config.json"
        if bundled_config.exists():
            shutil.copy2(bundled_config, config_file)


def prepare_runtime_environment(runtime_root: Path) -> None:
    # Create runtime directories first so chdir works on first launch.
    ensure_runtime_layout(runtime_root)
    os.chdir(runtime_root.parent)

def main() -> None:
    parser = argparse.ArgumentParser(description="Live Translator Tauri Sidecar Backend.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind backend.")
    parser.add_argument("--port", type=int, default=18080, help="Port to bind backend.")
    args = parser.parse_args()

    runtime_root = resolve_runtime_root()
    prepare_runtime_environment(runtime_root)

    config_path = runtime_root / "config" / "app_config.json"
    app = create_app(config_path=config_path)

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

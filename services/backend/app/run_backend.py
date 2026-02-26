from __future__ import annotations

import argparse
from pathlib import Path

import uvicorn

from .main import create_app


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Live Translator backend skeleton.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind.")
    parser.add_argument("--port", type=int, default=18080, help="Port to bind.")
    parser.add_argument(
        "--config",
        default="runtime/config/app_config.json",
        help="Path to app config file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = create_app(config_path=Path(args.config))
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()


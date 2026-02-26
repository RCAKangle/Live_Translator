from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class JsonLogFormatter(logging.Formatter):
    _BASE_KEYS = {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key in self._BASE_KEYS or key.startswith("_"):
                continue
            payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class PortableSizeRotatingHandler(logging.Handler):
    """Size-based rotating handler that avoids os.rename on Windows."""

    def __init__(
        self,
        *,
        file_path: Path,
        max_bytes: int,
        backup_count: int,
        encoding: str = "utf-8",
    ) -> None:
        super().__init__()
        self._file_path = file_path
        self._max_bytes = max_bytes
        self._backup_count = max(0, backup_count)
        self._encoding = encoding
        self._stream = self._file_path.open("a", encoding=self._encoding)

    def close(self) -> None:
        try:
            self._stream.close()
        finally:
            super().close()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            line = self.format(record) + "\n"
            encoded_size = len(line.encode(self._encoding))
            if self._file_path.exists():
                current_size = self._file_path.stat().st_size
            else:
                current_size = 0
            if self._max_bytes > 0 and current_size + encoded_size > self._max_bytes:
                self._rollover()
            self._stream.write(line)
            self._stream.flush()
        except Exception:
            self.handleError(record)

    def _rollover(self) -> None:
        self._stream.close()
        try:
            if self._backup_count > 0:
                for index in range(self._backup_count, 0, -1):
                    src = (
                        self._file_path
                        if index == 1
                        else self._file_path.with_name(f"{self._file_path.name}.{index - 1}")
                    )
                    dst = self._file_path.with_name(f"{self._file_path.name}.{index}")
                    if not src.exists():
                        continue
                    if dst.exists():
                        try:
                            dst.unlink()
                        except PermissionError:
                            continue
                    try:
                        shutil.copyfile(src, dst)
                    except PermissionError:
                        continue
            self._file_path.write_text("", encoding=self._encoding)
        except OSError:
            # Best-effort rotation: keep logging available even when rollover cannot complete.
            pass
        self._stream = self._file_path.open("a", encoding=self._encoding)


def configure_backend_logging(
    *,
    log_dir: Path,
    logger_name: str = "live_translator.backend",
    level: str | int = "INFO",
    max_bytes: int = 1_048_576,
    backup_count: int = 3,
) -> logging.Logger:
    if isinstance(level, int):
        resolved_level = level
    else:
        resolved_level = logging.getLevelName(str(level).strip().upper())
        if not isinstance(resolved_level, int):
            resolved_level = logging.INFO

    logging.raiseExceptions = False
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "backend.log"
    log_file.touch(exist_ok=True)

    logger = logging.getLogger(logger_name)
    logger.setLevel(resolved_level)
    logger.propagate = False

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    handler = PortableSizeRotatingHandler(
        file_path=log_file,
        max_bytes=max_bytes,
        backup_count=backup_count,
        encoding="utf-8",
    )
    handler.setLevel(resolved_level)
    handler.setFormatter(JsonLogFormatter())
    logger.addHandler(handler)
    return logger


def severity_to_log_level(severity: str) -> int:
    if severity == "info":
        return logging.INFO
    if severity == "warning":
        return logging.WARNING
    return logging.ERROR

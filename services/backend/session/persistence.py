from __future__ import annotations

import json
import threading
from pathlib import Path

from .display import SubtitleDisplayEntry


class SessionRecordJournal:
    def __init__(self, root_dir: Path) -> None:
        self._root_dir = root_dir
        self._lock = threading.Lock()
        self._active_session_id: str | None = None
        self._active_path: Path | None = None
        self._written_entries = 0

    def start_session(self, session_id: str) -> Path:
        safe_session_id = "".join(ch for ch in session_id if ch.isalnum() or ch in ("-", "_"))
        if not safe_session_id:
            raise ValueError("session_id must contain at least one alnum character")
        with self._lock:
            self._root_dir.mkdir(parents=True, exist_ok=True)
            file_path = self._root_dir / f"{safe_session_id}.jsonl"
            file_path.write_text("", encoding="utf-8")
            self._active_session_id = session_id
            self._active_path = file_path
            self._written_entries = 0
            return file_path

    def append_entry(self, entry: SubtitleDisplayEntry) -> None:
        with self._lock:
            if self._active_session_id is None or self._active_path is None:
                raise ValueError("session journal is not active")
            record = entry.to_dict()
            record["session_id"] = self._active_session_id
            line = json.dumps(record, ensure_ascii=False)
            with self._active_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
            self._written_entries += 1

    def close_session(self) -> tuple[Path | None, int]:
        with self._lock:
            result = (self._active_path, self._written_entries)
            self._active_session_id = None
            self._active_path = None
            self._written_entries = 0
            return result

    def active_session(self) -> tuple[str | None, Path | None]:
        with self._lock:
            return self._active_session_id, self._active_path

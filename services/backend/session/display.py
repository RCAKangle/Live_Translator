from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from packages.contracts import EntryStatus


@dataclass(frozen=True, slots=True)
class SubtitleDisplayEntry:
    entry_id: int
    source_text: str
    translated_text: str
    status: EntryStatus
    created_at_ms: int

    def to_dict(self) -> dict[str, object]:
        return {
            "entry_id": self.entry_id,
            "source_text": self.source_text,
            "translated_text": self.translated_text,
            "status": self.status.value,
            "created_at_ms": self.created_at_ms,
        }


class SessionSubtitleBuffer:
    def __init__(self, *, max_entries: int = 500) -> None:
        self._max_entries = max_entries
        self._next_id = 0
        self._entries: list[SubtitleDisplayEntry] = []
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._next_id = 0

    def append(
        self,
        *,
        source_text: str,
        translated_text: str,
        status: EntryStatus = EntryStatus.TRANSLATED,
    ) -> SubtitleDisplayEntry:
        source = source_text.strip()
        translated = translated_text.strip()
        with self._lock:
            self._next_id += 1
            entry = SubtitleDisplayEntry(
                entry_id=self._next_id,
                source_text=source,
                translated_text=translated,
                status=status,
                created_at_ms=time.time_ns() // 1_000_000,
            )
            self._entries.append(entry)
            if len(self._entries) > self._max_entries:
                self._entries = self._entries[-self._max_entries :]
            return entry

    def list_entries(
        self,
        *,
        since_entry_id: int | None = None,
        limit: int | None = None,
    ) -> list[SubtitleDisplayEntry]:
        with self._lock:
            items = list(self._entries)
            if since_entry_id is not None:
                items = [item for item in items if item.entry_id > since_entry_id]
            if limit is not None and limit >= 0:
                items = items[:limit]
            return items

    def index_snapshot(self) -> dict[str, int | None]:
        with self._lock:
            if not self._entries:
                return {
                    "count": 0,
                    "first_entry_id": None,
                    "last_entry_id": None,
                    "next_entry_id": self._next_id + 1,
                }
            return {
                "count": len(self._entries),
                "first_entry_id": self._entries[0].entry_id,
                "last_entry_id": self._entries[-1].entry_id,
                "next_entry_id": self._next_id + 1,
            }

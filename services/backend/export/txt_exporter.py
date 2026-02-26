from __future__ import annotations

import json
from pathlib import Path

from packages.contracts import EntryStatus, ExportDocument, Exporter, SessionEntry


def _format_clock(ms: int) -> str:
    total_ms = max(ms, 0)
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    seconds = (total_ms % 60_000) // 1000
    millis = total_ms % 1000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


def _format_entry_block(entry: SessionEntry, *, include_timestamps: bool) -> str:
    prefix = ""
    if include_timestamps:
        prefix = f"[{_format_clock(entry.started_at_ms)} - {_format_clock(entry.ended_at_ms)}] "
    source_line = f"{prefix}原文: {entry.source_text}"
    translated_line = f"{prefix}译文: {entry.translated_text or ''}"
    return source_line + "\n" + translated_line


class SessionTxtExporter(Exporter):
    def export_txt(self, document: ExportDocument, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        blocks = [
            _format_entry_block(entry, include_timestamps=document.include_timestamps)
            for entry in document.entries
        ]
        content = "\n\n".join(blocks).rstrip() + "\n"
        destination.write_text(content, encoding="utf-8")
        return destination


class SessionJournalTxtExporter:
    def __init__(self, exporter: SessionTxtExporter | None = None) -> None:
        self._exporter = exporter or SessionTxtExporter()

    def export_from_journal(
        self,
        *,
        journal_path: Path,
        destination: Path,
        include_timestamps: bool = True,
    ) -> Path:
        entries: list[SessionEntry] = []
        session_id: str | None = None
        for raw_line in journal_path.read_text(encoding="utf-8").splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            payload = json.loads(stripped)
            row_session_id = str(payload.get("session_id", ""))
            if not row_session_id:
                raise ValueError("journal line missing session_id")
            if session_id is None:
                session_id = row_session_id
            entries.append(
                SessionEntry(
                    session_id=row_session_id,
                    segment_id=f"entry-{int(payload.get('entry_id', 0))}",
                    status=EntryStatus(str(payload.get("status", EntryStatus.TRANSLATED.value))),
                    source_text=str(payload.get("source_text", "")),
                    translated_text=str(payload.get("translated_text", "")),
                    source_language="auto",
                    target_language="auto",
                    started_at_ms=int(payload.get("created_at_ms", 0)),
                    ended_at_ms=int(payload.get("created_at_ms", 0)),
                )
            )

        document = ExportDocument(
            session_id=session_id or "unknown",
            entries=entries,
            include_timestamps=include_timestamps,
        )
        return self._exporter.export_txt(document, destination)

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SegmentState(str, Enum):
    PARTIAL = "partial"
    FINAL = "final"


class EntryStatus(str, Enum):
    RECOGNIZING = "recognizing"
    RECOGNIZED = "recognized"
    TRANSLATING = "translating"
    TRANSLATED = "translated"
    FAILED = "failed"


@dataclass(slots=True)
class AudioFrame:
    session_id: str
    sequence_id: int
    timestamp_ms: int
    sample_rate: int
    channels: int
    pcm_bytes: bytes


@dataclass(slots=True)
class TranscriptSegment:
    session_id: str
    segment_id: str
    state: SegmentState
    source_language: str
    text: str
    started_at_ms: int
    ended_at_ms: int


@dataclass(slots=True)
class TranslationRequest:
    session_id: str
    segment_id: str
    source_text: str
    source_language: str
    target_language: str
    context_window: list[str] = field(default_factory=list)


@dataclass(slots=True)
class TranslationResult:
    session_id: str
    segment_id: str
    translated_text: str
    target_language: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class SessionEntry:
    session_id: str
    segment_id: str
    status: EntryStatus
    source_text: str
    translated_text: str | None
    source_language: str
    target_language: str
    started_at_ms: int
    ended_at_ms: int


@dataclass(slots=True)
class ExportDocument:
    session_id: str
    entries: list[SessionEntry]
    include_timestamps: bool = True


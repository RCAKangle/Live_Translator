from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence, runtime_checkable

from .types import (
    AudioFrame,
    ExportDocument,
    SessionEntry,
    TranscriptSegment,
    TranslationRequest,
    TranslationResult,
)


@runtime_checkable
class AudioCapture(Protocol):
    def start(self) -> None:
        """Start audio capture."""

    def stop(self) -> None:
        """Stop audio capture."""

    def read_frame(self) -> AudioFrame | None:
        """Return one frame if available, otherwise None."""


@runtime_checkable
class AsrEngine(Protocol):
    def transcribe(self, frame: AudioFrame) -> Sequence[TranscriptSegment]:
        """Transcribe one audio frame into zero or more segments."""


@runtime_checkable
class TranslationEngine(Protocol):
    def translate(self, request: TranslationRequest) -> TranslationResult:
        """Translate one transcript request."""


@runtime_checkable
class SessionStore(Protocol):
    def append(self, entry: SessionEntry) -> None:
        """Append one session entry."""

    def list_entries(self, session_id: str) -> Sequence[SessionEntry]:
        """Return stored entries for session."""


@runtime_checkable
class Exporter(Protocol):
    def export_txt(self, document: ExportDocument, destination: Path) -> Path:
        """Export session entries as txt."""


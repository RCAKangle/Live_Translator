from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Iterable

from packages.contracts import ContractError, ErrorCode, SegmentState, TranscriptSegment


@dataclass(slots=True)
class TranscriptRecord:
    record_id: str
    session_id: str
    segment_id: str
    status: SegmentState
    source_language: str
    text: str
    source: str
    started_at_ms: int
    ended_at_ms: int
    created_at_ms: int

    def to_dict(self) -> dict[str, object]:
        return {
            "record_id": self.record_id,
            "session_id": self.session_id,
            "segment_id": self.segment_id,
            "status": self.status.value,
            "source_language": self.source_language,
            "text": self.text,
            "source": self.source,
            "started_at_ms": self.started_at_ms,
            "ended_at_ms": self.ended_at_ms,
            "created_at_ms": self.created_at_ms,
        }


class TranscriptRecordBuilder:
    def __init__(self, *, session_id: str, source: str) -> None:
        self._session_id = session_id
        self._source = source
        self._sequence = 0

    def build(self, segments: Iterable[TranscriptSegment]) -> list[TranscriptRecord]:
        records: list[TranscriptRecord] = []
        for segment in segments:
            self._validate_segment(segment)
            text = segment.text.strip()
            if not text:
                continue
            self._sequence += 1
            started_at_ms = int(segment.started_at_ms)
            ended_at_ms = max(int(segment.ended_at_ms), started_at_ms)
            created_at_ms = time.time_ns() // 1_000_000
            records.append(
                TranscriptRecord(
                    record_id=f"{segment.session_id}:{segment.segment_id}:{self._sequence}",
                    session_id=segment.session_id,
                    segment_id=segment.segment_id,
                    status=segment.state,
                    source_language=segment.source_language,
                    text=text,
                    source=self._source,
                    started_at_ms=started_at_ms,
                    ended_at_ms=ended_at_ms,
                    created_at_ms=created_at_ms,
                )
            )
        return records

    def _validate_segment(self, segment: TranscriptSegment) -> None:
        if segment.session_id != self._session_id:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "Transcript segment session_id does not match record builder session",
                retriable=False,
                details={
                    "expected_session_id": self._session_id,
                    "actual_session_id": segment.session_id,
                },
            )


class TranscriptRecordStore:
    def __init__(self) -> None:
        self._items: list[TranscriptRecord] = []

    def append_many(self, records: Iterable[TranscriptRecord]) -> None:
        self._items.extend(records)

    def list_records(self, *, session_id: str) -> list[TranscriptRecord]:
        return [item for item in self._items if item.session_id == session_id]

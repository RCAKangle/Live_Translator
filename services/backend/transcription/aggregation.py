from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from packages.contracts import ContractError, ErrorCode, SegmentState, TranscriptSegment


@dataclass(slots=True)
class TranscriptAggregationResult:
    partial_updates: list[TranscriptSegment] = field(default_factory=list)
    finalized_segments: list[TranscriptSegment] = field(default_factory=list)


class TranscriptSegmentAggregator:
    def __init__(self, *, session_id: str) -> None:
        self._session_id = session_id
        self._partials: dict[str, TranscriptSegment] = {}

    def ingest(self, segments: Iterable[TranscriptSegment]) -> TranscriptAggregationResult:
        result = TranscriptAggregationResult()
        for segment in segments:
            self._validate_segment(segment)
            text = segment.text.strip()
            if not text:
                continue
            if segment.state == SegmentState.PARTIAL:
                merged = self._merge_partial(segment=segment, text=text)
                self._partials[segment.segment_id] = merged
                result.partial_updates.append(merged)
                continue

            finalized = self._finalize_segment(segment=segment, text=text)
            result.finalized_segments.append(finalized)
        return result

    def snapshot_partials(self) -> list[TranscriptSegment]:
        return sorted(
            self._partials.values(),
            key=lambda item: (item.started_at_ms, item.ended_at_ms, item.segment_id),
        )

    def flush(self) -> list[TranscriptSegment]:
        finalized: list[TranscriptSegment] = []
        for partial in self.snapshot_partials():
            finalized.append(
                TranscriptSegment(
                    session_id=partial.session_id,
                    segment_id=partial.segment_id,
                    state=SegmentState.FINAL,
                    source_language=partial.source_language,
                    text=partial.text,
                    started_at_ms=partial.started_at_ms,
                    ended_at_ms=partial.ended_at_ms,
                )
            )
        self._partials.clear()
        return finalized

    def _validate_segment(self, segment: TranscriptSegment) -> None:
        if segment.session_id != self._session_id:
            raise ContractError(
                ErrorCode.VALIDATION_FAILED,
                "Transcript segment session_id does not match aggregator session",
                retriable=False,
                details={
                    "expected_session_id": self._session_id,
                    "actual_session_id": segment.session_id,
                },
            )

    def _merge_partial(self, *, segment: TranscriptSegment, text: str) -> TranscriptSegment:
        existing = self._partials.get(segment.segment_id)
        if existing is None:
            return TranscriptSegment(
                session_id=segment.session_id,
                segment_id=segment.segment_id,
                state=SegmentState.PARTIAL,
                source_language=segment.source_language,
                text=text,
                started_at_ms=segment.started_at_ms,
                ended_at_ms=max(segment.ended_at_ms, segment.started_at_ms),
            )
        return TranscriptSegment(
            session_id=segment.session_id,
            segment_id=segment.segment_id,
            state=SegmentState.PARTIAL,
            source_language=segment.source_language or existing.source_language,
            text=text,
            started_at_ms=min(existing.started_at_ms, segment.started_at_ms),
            ended_at_ms=max(existing.ended_at_ms, segment.ended_at_ms, segment.started_at_ms),
        )

    def _finalize_segment(self, *, segment: TranscriptSegment, text: str) -> TranscriptSegment:
        existing = self._partials.pop(segment.segment_id, None)
        started_at_ms = segment.started_at_ms
        ended_at_ms = max(segment.ended_at_ms, segment.started_at_ms)
        if existing is not None:
            started_at_ms = min(started_at_ms, existing.started_at_ms)
            ended_at_ms = max(ended_at_ms, existing.ended_at_ms)
        return TranscriptSegment(
            session_id=segment.session_id,
            segment_id=segment.segment_id,
            state=SegmentState.FINAL,
            source_language=segment.source_language or (existing.source_language if existing else "auto"),
            text=text,
            started_at_ms=started_at_ms,
            ended_at_ms=ended_at_ms,
        )

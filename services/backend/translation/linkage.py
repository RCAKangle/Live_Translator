from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from packages.contracts import (
    ContractError,
    ErrorCode,
    SegmentState,
    TranscriptSegment,
    TranslationEngine,
    TranslationRequest,
    TranslationResult,
)
from services.backend.translation.context import TranslationContextStitcher


@dataclass(slots=True)
class TranslationStreamOutcome:
    translated_results: list[TranslationResult] = field(default_factory=list)
    skipped_partial_count: int = 0
    replaced_partial_segment_ids: list[str] = field(default_factory=list)


class TranscriptTranslationLinker:
    """Bridge transcript stream to translation engine with final-priority behavior."""

    def __init__(
        self,
        *,
        session_id: str,
        target_language: str,
        translation_engine: TranslationEngine,
        translate_partial: bool = False,
        context_stitcher: TranslationContextStitcher | None = None,
    ) -> None:
        self._session_id = session_id
        self._target_language = self._normalize_target_language(target_language)
        self._translation_engine = translation_engine
        self._translate_partial = translate_partial
        self._context_stitcher = context_stitcher
        self._finalized_segment_ids: set[str] = set()
        self._translated_partial_segment_ids: set[str] = set()

    @property
    def target_language(self) -> str:
        return self._target_language

    def set_target_language(self, target_language: str) -> None:
        self._target_language = self._normalize_target_language(target_language)

    def process(self, segments: Iterable[TranscriptSegment]) -> TranslationStreamOutcome:
        outcome = TranslationStreamOutcome()
        for segment in segments:
            self._validate_segment_session(segment)
            text = segment.text.strip()
            if not text:
                continue

            if segment.state == SegmentState.PARTIAL:
                if not self._translate_partial or segment.segment_id in self._finalized_segment_ids:
                    outcome.skipped_partial_count += 1
                    continue
                translated = self._translate_segment(segment)
                self._translated_partial_segment_ids.add(segment.segment_id)
                outcome.translated_results.append(translated)
                continue

            translated = self._translate_segment(segment)
            self._finalized_segment_ids.add(segment.segment_id)
            if segment.segment_id in self._translated_partial_segment_ids:
                self._translated_partial_segment_ids.remove(segment.segment_id)
                outcome.replaced_partial_segment_ids.append(segment.segment_id)
            outcome.translated_results.append(translated)
        return outcome

    def _validate_segment_session(self, segment: TranscriptSegment) -> None:
        if segment.session_id == self._session_id:
            return
        raise ContractError(
            ErrorCode.VALIDATION_FAILED,
            "Transcript segment session_id does not match translation linker session",
            retriable=False,
            details={
                "expected_session_id": self._session_id,
                "actual_session_id": segment.session_id,
            },
        )

    def _translate_segment(self, segment: TranscriptSegment) -> TranslationResult:
        prepared = self._prepare_for_translation(segment)
        request = TranslationRequest(
            session_id=segment.session_id,
            segment_id=segment.segment_id,
            source_text=prepared.source_text,
            source_language=segment.source_language,
            target_language=self._target_language,
            context_window=prepared.context_window,
        )
        result = self._translation_engine.translate(request)
        metadata = dict(result.metadata)
        metadata["segment_state"] = segment.state.value
        metadata["stitched"] = prepared.stitched
        metadata["context_items"] = len(prepared.context_window)
        return TranslationResult(
            session_id=result.session_id,
            segment_id=result.segment_id,
            translated_text=result.translated_text,
            target_language=result.target_language,
            metadata=metadata,
        )

    def _prepare_for_translation(self, segment: TranscriptSegment):
        if self._context_stitcher is None:
            return _PreparedTranslation(
                source_text=segment.text.strip(),
                context_window=[],
                stitched=False,
            )
        prepared = self._context_stitcher.prepare(segment)
        return _PreparedTranslation(
            source_text=prepared.source_text,
            context_window=prepared.context_window,
            stitched=prepared.stitched,
        )

    def _normalize_target_language(self, value: str) -> str:
        normalized = value.strip()
        if normalized:
            return normalized
        raise ContractError(
            ErrorCode.VALIDATION_FAILED,
            "target_language must not be empty",
            retriable=False,
        )


@dataclass(slots=True)
class _PreparedTranslation:
    source_text: str
    context_window: list[str]
    stitched: bool

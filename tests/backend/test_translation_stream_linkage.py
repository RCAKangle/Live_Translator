from __future__ import annotations

import unittest

from packages.contracts import (
    ContractError,
    ErrorCode,
    SegmentState,
    TranscriptSegment,
    TranslationRequest,
    TranslationResult,
)
from services.backend.translation import TranscriptTranslationLinker, TranslationContextStitcher


class FakeTranslationEngine:
    def __init__(self) -> None:
        self.requests: list[TranslationRequest] = []

    def translate(self, request: TranslationRequest) -> TranslationResult:
        self.requests.append(request)
        return TranslationResult(
            session_id=request.session_id,
            segment_id=request.segment_id,
            translated_text=f"[translated] {request.source_text}",
            target_language=request.target_language,
            metadata={"provider": "fake"},
        )


class TranslationStreamLinkageTests(unittest.TestCase):
    def _segment(
        self,
        *,
        session_id: str,
        segment_id: str,
        state: SegmentState,
        text: str,
        source_language: str = "en",
    ) -> TranscriptSegment:
        return TranscriptSegment(
            session_id=session_id,
            segment_id=segment_id,
            state=state,
            source_language=source_language,
            text=text,
            started_at_ms=1000,
            ended_at_ms=1200,
        )

    def test_final_priority_skips_partial_when_partial_translation_disabled(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="s-1",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=False,
        )
        outcome = linker.process(
            [
                self._segment(
                    session_id="s-1",
                    segment_id="seg-1",
                    state=SegmentState.PARTIAL,
                    text="hello par",
                ),
                self._segment(
                    session_id="s-1",
                    segment_id="seg-1",
                    state=SegmentState.FINAL,
                    text="hello final",
                ),
            ]
        )
        self.assertEqual(outcome.skipped_partial_count, 1)
        self.assertEqual(len(outcome.translated_results), 1)
        self.assertEqual(outcome.translated_results[0].segment_id, "seg-1")
        self.assertEqual(outcome.translated_results[0].metadata["segment_state"], "final")
        self.assertEqual(len(engine.requests), 1)
        self.assertEqual(engine.requests[0].source_text, "hello final")

    def test_partial_optional_mode_translates_partial_and_replaces_with_final(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="s-2",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=True,
        )
        outcome = linker.process(
            [
                self._segment(
                    session_id="s-2",
                    segment_id="seg-2",
                    state=SegmentState.PARTIAL,
                    text="draft text",
                ),
                self._segment(
                    session_id="s-2",
                    segment_id="seg-2",
                    state=SegmentState.FINAL,
                    text="final text",
                ),
            ]
        )
        self.assertEqual(outcome.skipped_partial_count, 0)
        self.assertEqual(len(outcome.translated_results), 2)
        self.assertEqual(outcome.translated_results[0].metadata["segment_state"], "partial")
        self.assertEqual(outcome.translated_results[1].metadata["segment_state"], "final")
        self.assertEqual(outcome.replaced_partial_segment_ids, ["seg-2"])
        self.assertEqual(len(engine.requests), 2)
        self.assertEqual(engine.requests[0].source_text, "draft text")
        self.assertEqual(engine.requests[1].source_text, "final text")

    def test_final_priority_skips_late_partial_after_segment_finalized(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="s-3",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=True,
        )
        outcome = linker.process(
            [
                self._segment(
                    session_id="s-3",
                    segment_id="seg-3",
                    state=SegmentState.FINAL,
                    text="already final",
                ),
                self._segment(
                    session_id="s-3",
                    segment_id="seg-3",
                    state=SegmentState.PARTIAL,
                    text="late partial",
                ),
            ]
        )
        self.assertEqual(outcome.skipped_partial_count, 1)
        self.assertEqual(len(outcome.translated_results), 1)
        self.assertEqual(outcome.translated_results[0].metadata["segment_state"], "final")
        self.assertEqual(len(engine.requests), 1)

    def test_mismatched_session_raises_validation_error(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="session-a",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=False,
        )
        with self.assertRaises(ContractError) as context:
            linker.process(
                [
                    self._segment(
                        session_id="session-b",
                        segment_id="seg-1",
                        state=SegmentState.FINAL,
                        text="hello",
                    )
                ]
            )
        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_set_target_language_switches_subsequent_translation_requests(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="s-4",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=False,
        )

        linker.process(
            [
                self._segment(
                    session_id="s-4",
                    segment_id="seg-1",
                    state=SegmentState.FINAL,
                    text="first",
                )
            ]
        )
        linker.set_target_language("ja")
        linker.process(
            [
                self._segment(
                    session_id="s-4",
                    segment_id="seg-2",
                    state=SegmentState.FINAL,
                    text="second",
                )
            ]
        )

        self.assertEqual(engine.requests[0].target_language, "zh-CN")
        self.assertEqual(engine.requests[1].target_language, "ja")

    def test_set_target_language_rejects_empty_value(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="s-5",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=False,
        )
        with self.assertRaises(ContractError) as context:
            linker.set_target_language("   ")
        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_context_stitcher_applies_merge_punctuation_and_context_window(self) -> None:
        engine = FakeTranslationEngine()
        linker = TranscriptTranslationLinker(
            session_id="s-6",
            target_language="zh-CN",
            translation_engine=engine,
            translate_partial=False,
            context_stitcher=TranslationContextStitcher(
                max_context_items=2,
                short_sentence_threshold=8,
                enable_short_sentence_merge=True,
                enable_punctuation_completion=True,
            ),
        )

        linker.process(
            [
                self._segment(
                    session_id="s-6",
                    segment_id="seg-1",
                    state=SegmentState.FINAL,
                    text="ok",
                ),
                self._segment(
                    session_id="s-6",
                    segment_id="seg-2",
                    state=SegmentState.FINAL,
                    text="next step",
                ),
            ]
        )

        self.assertEqual(len(engine.requests), 2)
        self.assertEqual(engine.requests[0].source_text, "ok.")
        self.assertEqual(engine.requests[0].context_window, [])
        self.assertEqual(engine.requests[1].source_text, "ok. next step.")
        self.assertEqual(engine.requests[1].context_window, ["ok."])


if __name__ == "__main__":
    unittest.main()

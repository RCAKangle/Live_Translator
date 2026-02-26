from __future__ import annotations

import unittest

from packages.contracts import SegmentState, TranscriptSegment
from services.backend.translation import TranslationContextStitcher


class TranslationContextStrategyTests(unittest.TestCase):
    def _segment(
        self,
        *,
        segment_id: str,
        state: SegmentState,
        text: str,
    ) -> TranscriptSegment:
        return TranscriptSegment(
            session_id="session-1",
            segment_id=segment_id,
            state=state,
            source_language="en",
            text=text,
            started_at_ms=1000,
            ended_at_ms=1100,
        )

    def test_punctuation_completion_for_final_segment(self) -> None:
        stitcher = TranslationContextStitcher(
            enable_short_sentence_merge=False,
            enable_punctuation_completion=True,
        )
        prepared = stitcher.prepare(
            self._segment(segment_id="seg-1", state=SegmentState.FINAL, text="hello world")
        )
        self.assertEqual(prepared.source_text, "hello world.")
        self.assertEqual(prepared.context_window, [])
        self.assertFalse(prepared.stitched)

    def test_short_sentence_merge_uses_previous_short_history(self) -> None:
        stitcher = TranslationContextStitcher(
            max_context_items=3,
            short_sentence_threshold=8,
            enable_short_sentence_merge=True,
            enable_punctuation_completion=True,
        )
        first = stitcher.prepare(
            self._segment(segment_id="seg-1", state=SegmentState.FINAL, text="ok")
        )
        second = stitcher.prepare(
            self._segment(segment_id="seg-2", state=SegmentState.FINAL, text="keep going")
        )
        self.assertEqual(first.source_text, "ok.")
        self.assertEqual(second.source_text, "ok. keep going.")
        self.assertTrue(second.stitched)

    def test_segmented_translation_context_window_is_limited(self) -> None:
        stitcher = TranslationContextStitcher(
            max_context_items=2,
            enable_short_sentence_merge=False,
            enable_punctuation_completion=True,
        )
        stitcher.prepare(self._segment(segment_id="seg-1", state=SegmentState.FINAL, text="one"))
        stitcher.prepare(self._segment(segment_id="seg-2", state=SegmentState.FINAL, text="two"))
        prepared = stitcher.prepare(
            self._segment(segment_id="seg-3", state=SegmentState.FINAL, text="three")
        )
        self.assertEqual(prepared.context_window, ["one.", "two."])

    def test_partial_segment_does_not_apply_final_punctuation_or_history_append(self) -> None:
        stitcher = TranslationContextStitcher(enable_short_sentence_merge=False)
        partial = stitcher.prepare(
            self._segment(segment_id="seg-1", state=SegmentState.PARTIAL, text="draft text")
        )
        follow = stitcher.prepare(
            self._segment(segment_id="seg-2", state=SegmentState.FINAL, text="final text")
        )
        self.assertEqual(partial.source_text, "draft text")
        self.assertEqual(partial.context_window, [])
        self.assertEqual(follow.context_window, [])


if __name__ == "__main__":
    unittest.main()


import unittest

from packages.contracts import ContractError, ErrorCode, SegmentState, TranscriptSegment
from services.backend.transcription import TranscriptAggregationResult, TranscriptSegmentAggregator


def _segment(
    *,
    session_id: str = "s-1",
    segment_id: str = "seg-1",
    state: SegmentState,
    text: str,
    start: int = 1000,
    end: int = 1200,
    source_language: str = "en",
) -> TranscriptSegment:
    return TranscriptSegment(
        session_id=session_id,
        segment_id=segment_id,
        state=state,
        source_language=source_language,
        text=text,
        started_at_ms=start,
        ended_at_ms=end,
    )


class TranscriptAggregationTests(unittest.TestCase):
    def test_partial_updates_are_merged_by_segment_id(self) -> None:
        aggregator = TranscriptSegmentAggregator(session_id="s-1")
        first = _segment(state=SegmentState.PARTIAL, text="hel", start=1000, end=1100)
        second = _segment(state=SegmentState.PARTIAL, text="hello", start=1000, end=1300)

        first_result = aggregator.ingest([first])
        second_result = aggregator.ingest([second])

        self.assertEqual(len(first_result.partial_updates), 1)
        self.assertEqual(first_result.partial_updates[0].text, "hel")
        self.assertEqual(len(second_result.partial_updates), 1)
        self.assertEqual(second_result.partial_updates[0].text, "hello")
        self.assertEqual(len(aggregator.snapshot_partials()), 1)

    def test_final_segment_consumes_partial_and_emits_aggregated_final(self) -> None:
        aggregator = TranscriptSegmentAggregator(session_id="s-1")
        aggregator.ingest([_segment(state=SegmentState.PARTIAL, text="hello wor", start=1000, end=1400)])

        result = aggregator.ingest(
            [_segment(state=SegmentState.FINAL, text="hello world", start=1100, end=1600)]
        )

        self.assertEqual(len(result.finalized_segments), 1)
        finalized = result.finalized_segments[0]
        self.assertEqual(finalized.text, "hello world")
        self.assertEqual(finalized.started_at_ms, 1000)
        self.assertEqual(finalized.ended_at_ms, 1600)
        self.assertEqual(len(aggregator.snapshot_partials()), 0)

    def test_flush_turns_remaining_partials_into_final_segments(self) -> None:
        aggregator = TranscriptSegmentAggregator(session_id="s-1")
        aggregator.ingest(
            [
                _segment(
                    segment_id="seg-1",
                    state=SegmentState.PARTIAL,
                    text="hello",
                    start=1000,
                    end=1200,
                ),
                _segment(
                    segment_id="seg-2",
                    state=SegmentState.PARTIAL,
                    text="world",
                    start=1250,
                    end=1450,
                ),
            ]
        )

        flushed = aggregator.flush()

        self.assertEqual([item.segment_id for item in flushed], ["seg-1", "seg-2"])
        self.assertTrue(all(item.state == SegmentState.FINAL for item in flushed))
        self.assertEqual(len(aggregator.snapshot_partials()), 0)

    def test_empty_text_segments_are_ignored(self) -> None:
        aggregator = TranscriptSegmentAggregator(session_id="s-1")
        result = aggregator.ingest(
            [
                _segment(state=SegmentState.PARTIAL, text="   "),
                _segment(state=SegmentState.FINAL, text="", start=1200, end=1300),
            ]
        )

        self.assertEqual(result, TranscriptAggregationResult(partial_updates=[], finalized_segments=[]))

    def test_mismatched_session_id_raises_typed_error(self) -> None:
        aggregator = TranscriptSegmentAggregator(session_id="s-1")
        with self.assertRaises(ContractError) as context:
            aggregator.ingest(
                [_segment(session_id="s-2", state=SegmentState.PARTIAL, text="hello")]
            )

        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)


if __name__ == "__main__":
    unittest.main()

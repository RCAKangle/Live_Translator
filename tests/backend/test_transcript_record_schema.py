import unittest

from packages.contracts import ContractError, ErrorCode, SegmentState, TranscriptSegment
from services.backend.transcription import (
    TranscriptRecordBuilder,
    TranscriptRecordStore,
)


def _segment(
    *,
    session_id: str = "s-1",
    segment_id: str = "seg-1",
    state: SegmentState,
    source_language: str = "en",
    text: str = "hello",
    started_at_ms: int = 1000,
    ended_at_ms: int = 1200,
) -> TranscriptSegment:
    return TranscriptSegment(
        session_id=session_id,
        segment_id=segment_id,
        state=state,
        source_language=source_language,
        text=text,
        started_at_ms=started_at_ms,
        ended_at_ms=ended_at_ms,
    )


class TranscriptRecordSchemaTests(unittest.TestCase):
    def test_builder_creates_standard_record_fields(self) -> None:
        builder = TranscriptRecordBuilder(session_id="s-1", source="asr.openai_compatible")
        records = builder.build(
            [_segment(state=SegmentState.PARTIAL, text="hel"), _segment(state=SegmentState.FINAL, text="hello")]
        )

        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].text, "hel")
        self.assertEqual(records[0].status, SegmentState.PARTIAL)
        self.assertEqual(records[0].source, "asr.openai_compatible")
        self.assertEqual(records[1].status, SegmentState.FINAL)
        self.assertTrue(records[0].record_id.startswith("s-1:seg-1:"))

    def test_builder_normalizes_invalid_time_range(self) -> None:
        builder = TranscriptRecordBuilder(session_id="s-1", source="asr.openai_compatible")
        records = builder.build(
            [
                _segment(
                    state=SegmentState.FINAL,
                    started_at_ms=2000,
                    ended_at_ms=1500,
                )
            ]
        )

        self.assertEqual(records[0].started_at_ms, 2000)
        self.assertEqual(records[0].ended_at_ms, 2000)

    def test_builder_rejects_mismatched_session(self) -> None:
        builder = TranscriptRecordBuilder(session_id="s-1", source="asr.openai_compatible")

        with self.assertRaises(ContractError) as context:
            builder.build([_segment(session_id="s-2", state=SegmentState.FINAL)])

        self.assertEqual(context.exception.code, ErrorCode.VALIDATION_FAILED)

    def test_store_preserves_append_order(self) -> None:
        builder = TranscriptRecordBuilder(session_id="s-1", source="asr.openai_compatible")
        first = builder.build([_segment(segment_id="seg-1", state=SegmentState.PARTIAL, started_at_ms=1000)])
        second = builder.build([_segment(segment_id="seg-2", state=SegmentState.FINAL, started_at_ms=1100)])

        store = TranscriptRecordStore()
        store.append_many(first)
        store.append_many(second)

        records = store.list_records(session_id="s-1")
        self.assertEqual([record.segment_id for record in records], ["seg-1", "seg-2"])
        self.assertEqual(records[0].status, SegmentState.PARTIAL)
        self.assertEqual(records[1].status, SegmentState.FINAL)

    def test_record_to_dict_contains_required_fields(self) -> None:
        builder = TranscriptRecordBuilder(session_id="s-1", source="asr.openai_compatible")
        record = builder.build([_segment(state=SegmentState.FINAL)])[0]

        payload = record.to_dict()

        self.assertEqual(
            sorted(payload.keys()),
            [
                "created_at_ms",
                "ended_at_ms",
                "record_id",
                "segment_id",
                "session_id",
                "source",
                "source_language",
                "started_at_ms",
                "status",
                "text",
            ],
        )
        self.assertEqual(payload["status"], "final")


if __name__ == "__main__":
    unittest.main()

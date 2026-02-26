import unittest

from packages.contracts import AudioFrame
from services.backend.audio.buffering import AudioFrameChunker, AudioFrameQueue


class AudioBufferingTests(unittest.TestCase):
    def test_chunker_splits_pcm_into_fixed_frames(self) -> None:
        chunker = AudioFrameChunker(
            session_id="s-1",
            sample_rate=16000,
            channels=1,
            frame_duration_ms=100,
        )
        bytes_per_frame = chunker.bytes_per_frame
        payload = (b"\x01\x02" * (bytes_per_frame // 2 * 2))[: bytes_per_frame * 2]

        frames = chunker.ingest(payload, capture_timestamp_ms=1000)

        self.assertEqual(len(frames), 2)
        self.assertEqual(frames[0].sequence_id, 1)
        self.assertEqual(frames[1].sequence_id, 2)
        self.assertEqual(frames[0].timestamp_ms, 1000)
        self.assertEqual(frames[1].timestamp_ms, 1100)
        self.assertEqual(len(frames[0].pcm_bytes), bytes_per_frame)

    def test_chunker_keeps_remainder_until_next_ingest(self) -> None:
        chunker = AudioFrameChunker(
            session_id="s-2",
            sample_rate=16000,
            channels=1,
            frame_duration_ms=100,
        )
        half = chunker.bytes_per_frame // 2

        first_batch = chunker.ingest(b"\x00" * half, capture_timestamp_ms=2000)
        second_batch = chunker.ingest(b"\x11" * half, capture_timestamp_ms=2050)

        self.assertEqual(first_batch, [])
        self.assertEqual(len(second_batch), 1)
        self.assertEqual(second_batch[0].timestamp_ms, 2000)
        self.assertEqual(len(chunker.pending_bytes), 0)

    def test_queue_preserves_fifo_order(self) -> None:
        queue = AudioFrameQueue(max_frames=3)
        frame1 = AudioFrame("s", 1, 1000, 16000, 1, b"a")
        frame2 = AudioFrame("s", 2, 1100, 16000, 1, b"b")

        queue.push(frame1)
        queue.push(frame2)

        self.assertEqual(queue.pop(), frame1)
        self.assertEqual(queue.pop(), frame2)
        self.assertIsNone(queue.pop())

    def test_queue_drops_oldest_when_full(self) -> None:
        queue = AudioFrameQueue(max_frames=2)
        frame1 = AudioFrame("s", 1, 1000, 16000, 1, b"a")
        frame2 = AudioFrame("s", 2, 1100, 16000, 1, b"b")
        frame3 = AudioFrame("s", 3, 1200, 16000, 1, b"c")

        queue.push(frame1)
        queue.push(frame2)
        queue.push(frame3)

        self.assertEqual(queue.dropped_count, 1)
        self.assertEqual(queue.pop(), frame2)
        self.assertEqual(queue.pop(), frame3)


if __name__ == "__main__":
    unittest.main()


from __future__ import annotations

import queue
import time
from dataclasses import dataclass, field

from packages.contracts import AudioFrame


@dataclass(slots=True)
class AudioFrameChunker:
    session_id: str
    sample_rate: int
    channels: int
    frame_duration_ms: int = 100
    bytes_per_sample: int = 2
    _sequence_id: int = field(init=False, default=0)
    _next_timestamp_ms: int | None = field(init=False, default=None)
    _pending: bytearray = field(init=False, default_factory=bytearray)

    @property
    def samples_per_frame(self) -> int:
        return int(self.sample_rate * self.frame_duration_ms / 1000)

    @property
    def bytes_per_frame(self) -> int:
        return self.samples_per_frame * self.channels * self.bytes_per_sample

    @property
    def pending_bytes(self) -> bytes:
        return bytes(self._pending)

    def ingest(self, pcm_bytes: bytes, *, capture_timestamp_ms: int | None = None) -> list[AudioFrame]:
        if capture_timestamp_ms is None:
            capture_timestamp_ms = time.time_ns() // 1_000_000

        if self._next_timestamp_ms is None:
            self._next_timestamp_ms = capture_timestamp_ms

        self._pending.extend(pcm_bytes)
        frames: list[AudioFrame] = []
        frame_size = self.bytes_per_frame

        while len(self._pending) >= frame_size:
            chunk = bytes(self._pending[:frame_size])
            del self._pending[:frame_size]
            self._sequence_id += 1
            frames.append(
                AudioFrame(
                    session_id=self.session_id,
                    sequence_id=self._sequence_id,
                    timestamp_ms=int(self._next_timestamp_ms),
                    sample_rate=self.sample_rate,
                    channels=self.channels,
                    pcm_bytes=chunk,
                )
            )
            self._next_timestamp_ms += self.frame_duration_ms

        return frames


@dataclass(slots=True)
class AudioFrameQueue:
    max_frames: int = 32
    _queue: queue.Queue[AudioFrame] = field(init=False)
    _dropped_count: int = field(init=False, default=0)

    def __post_init__(self) -> None:
        self._queue = queue.Queue(maxsize=self.max_frames)

    @property
    def dropped_count(self) -> int:
        return self._dropped_count

    @property
    def size(self) -> int:
        return int(self._queue.qsize())

    def push(self, frame: AudioFrame) -> None:
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            _ = self._queue.get_nowait()
            self._dropped_count += 1
            self._queue.put_nowait(frame)

    def pop(self, timeout_seconds: float | None = None) -> AudioFrame | None:
        try:
            if timeout_seconds is None:
                return self._queue.get_nowait()
            return self._queue.get(timeout=timeout_seconds)
        except queue.Empty:
            return None


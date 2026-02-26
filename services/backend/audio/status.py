from __future__ import annotations

import audioop
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AudioInputStatus:
    source: str
    sample_rate: int
    channels: int
    capturing: bool
    activity_level: float
    peak_level: float
    last_update_ms: int | None

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "capturing": self.capturing,
            "activity_level": round(self.activity_level, 6),
            "peak_level": round(self.peak_level, 6),
            "last_update_ms": self.last_update_ms,
        }


class AudioInputStatusTracker:
    def __init__(self, *, source: str, sample_rate: int = 16000, channels: int = 1) -> None:
        self._source = source
        self._sample_rate = sample_rate
        self._channels = channels
        self._capturing = False
        self._activity_level = 0.0
        self._peak_level = 0.0
        self._last_update_ms: int | None = None
        self._lock = threading.Lock()

    def set_source(self, source: str, *, sample_rate: int | None = None, channels: int | None = None) -> None:
        with self._lock:
            self._source = source
            if sample_rate is not None:
                self._sample_rate = sample_rate
            if channels is not None:
                self._channels = channels
            self._last_update_ms = time.time_ns() // 1_000_000

    def set_capturing(self, capturing: bool) -> None:
        with self._lock:
            self._capturing = capturing
            self._last_update_ms = time.time_ns() // 1_000_000
            if not capturing:
                self._activity_level = 0.0
                self._peak_level = 0.0

    def ingest_pcm(self, pcm_bytes: bytes, *, sample_width: int = 2) -> None:
        if not pcm_bytes:
            return
        # PCM16 normalization to [0, 1] based on signed int16 range.
        rms = float(audioop.rms(pcm_bytes, sample_width))
        peak = float(audioop.max(pcm_bytes, sample_width))
        max_value = float(2 ** (sample_width * 8 - 1))
        with self._lock:
            self._activity_level = min(max(rms / max_value, 0.0), 1.0)
            self._peak_level = min(max(peak / max_value, 0.0), 1.0)
            self._last_update_ms = time.time_ns() // 1_000_000

    def snapshot(self) -> AudioInputStatus:
        with self._lock:
            return AudioInputStatus(
                source=self._source,
                sample_rate=self._sample_rate,
                channels=self._channels,
                capturing=self._capturing,
                activity_level=self._activity_level,
                peak_level=self._peak_level,
                last_update_ms=self._last_update_ms,
            )


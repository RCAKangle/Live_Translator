from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class E2ELatencySample:
    sample_id: int
    audio_input_at_ms: int
    displayed_at_ms: int
    latency_ms: int
    session_id: str | None
    segment_id: str | None

    def to_dict(self) -> dict[str, object]:
        return {
            "sample_id": self.sample_id,
            "audio_input_at_ms": self.audio_input_at_ms,
            "displayed_at_ms": self.displayed_at_ms,
            "latency_ms": self.latency_ms,
            "session_id": self.session_id,
            "segment_id": self.segment_id,
        }


class EndToEndLatencyTracker:
    def __init__(self, *, max_samples: int = 2000) -> None:
        self._max_samples = max_samples
        self._samples: list[E2ELatencySample] = []
        self._next_sample_id = 0
        self._lock = threading.Lock()

    def record(
        self,
        *,
        audio_input_at_ms: int,
        displayed_at_ms: int | None = None,
        session_id: str | None = None,
        segment_id: str | None = None,
    ) -> E2ELatencySample:
        if audio_input_at_ms < 0:
            raise ValueError("audio_input_at_ms must be >= 0")
        resolved_displayed_at_ms = (
            displayed_at_ms if displayed_at_ms is not None else time.time_ns() // 1_000_000
        )
        if resolved_displayed_at_ms < audio_input_at_ms:
            raise ValueError("displayed_at_ms must be >= audio_input_at_ms")
        latency_ms = resolved_displayed_at_ms - audio_input_at_ms
        with self._lock:
            self._next_sample_id += 1
            sample = E2ELatencySample(
                sample_id=self._next_sample_id,
                audio_input_at_ms=audio_input_at_ms,
                displayed_at_ms=resolved_displayed_at_ms,
                latency_ms=latency_ms,
                session_id=session_id,
                segment_id=segment_id,
            )
            self._samples.append(sample)
            if len(self._samples) > self._max_samples:
                self._samples = self._samples[-self._max_samples :]
            return sample

    def recent(self, *, limit: int = 20) -> list[dict[str, object]]:
        if limit < 0:
            raise ValueError("limit must be >= 0")
        with self._lock:
            if limit == 0:
                return []
            selected = self._samples[-limit:]
            return [sample.to_dict() for sample in selected]

    def snapshot(self, *, window: int = 200) -> dict[str, object]:
        if window <= 0:
            raise ValueError("window must be > 0")
        with self._lock:
            total = len(self._samples)
            if total == 0:
                return {
                    "total_samples": 0,
                    "window_samples": 0,
                    "min_latency_ms": None,
                    "max_latency_ms": None,
                    "avg_latency_ms": None,
                    "p50_latency_ms": None,
                    "p95_latency_ms": None,
                    "p99_latency_ms": None,
                    "last_latency_ms": None,
                    "generated_at_ms": time.time_ns() // 1_000_000,
                }
            selected = self._samples[-window:]
            latencies = sorted(sample.latency_ms for sample in selected)
            count = len(latencies)
            return {
                "total_samples": total,
                "window_samples": count,
                "min_latency_ms": latencies[0],
                "max_latency_ms": latencies[-1],
                "avg_latency_ms": round(sum(latencies) / count, 2),
                "p50_latency_ms": _percentile(latencies, 50),
                "p95_latency_ms": _percentile(latencies, 95),
                "p99_latency_ms": _percentile(latencies, 99),
                "last_latency_ms": selected[-1].latency_ms,
                "generated_at_ms": time.time_ns() // 1_000_000,
            }

    def clear(self) -> int:
        with self._lock:
            removed = len(self._samples)
            self._samples.clear()
            self._next_sample_id = 0
            return removed


def _percentile(values: list[int], percentile: int) -> int:
    if not values:
        raise ValueError("values must not be empty")
    if percentile < 0 or percentile > 100:
        raise ValueError("percentile must be between 0 and 100")
    rank = math.ceil((percentile / 100) * len(values))
    index = min(max(rank - 1, 0), len(values) - 1)
    return values[index]

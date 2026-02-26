from __future__ import annotations

import threading
import time
import tracemalloc
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    captured_at_ms: int
    active_threads: int
    daemon_threads: int
    non_daemon_threads: int
    tracemalloc_current_kb: int
    tracemalloc_peak_kb: int

    def to_dict(self) -> dict[str, int]:
        return {
            "captured_at_ms": self.captured_at_ms,
            "active_threads": self.active_threads,
            "daemon_threads": self.daemon_threads,
            "non_daemon_threads": self.non_daemon_threads,
            "tracemalloc_current_kb": self.tracemalloc_current_kb,
            "tracemalloc_peak_kb": self.tracemalloc_peak_kb,
        }


class RuntimeStabilityMonitor:
    def __init__(self) -> None:
        if not tracemalloc.is_tracing():
            tracemalloc.start(10)
        self._baseline = self.snapshot()

    def snapshot(self) -> RuntimeSnapshot:
        current, peak = tracemalloc.get_traced_memory()
        threads = list(threading.enumerate())
        daemon_threads = sum(1 for item in threads if item.daemon)
        active_threads = len(threads)
        return RuntimeSnapshot(
            captured_at_ms=time.time_ns() // 1_000_000,
            active_threads=active_threads,
            daemon_threads=daemon_threads,
            non_daemon_threads=active_threads - daemon_threads,
            tracemalloc_current_kb=current // 1024,
            tracemalloc_peak_kb=peak // 1024,
        )

    def reset_baseline(self) -> RuntimeSnapshot:
        if tracemalloc.is_tracing():
            tracemalloc.reset_peak()
        self._baseline = self.snapshot()
        return self._baseline

    def report(
        self,
        *,
        thread_delta_limit: int = 4,
        memory_delta_kb_limit: int = 20_480,
    ) -> dict[str, object]:
        if thread_delta_limit < 0:
            raise ValueError("thread_delta_limit must be >= 0")
        if memory_delta_kb_limit < 0:
            raise ValueError("memory_delta_kb_limit must be >= 0")

        current = self.snapshot()
        baseline = self._baseline
        thread_delta = current.active_threads - baseline.active_threads
        memory_delta_kb = current.tracemalloc_current_kb - baseline.tracemalloc_current_kb
        healthy = thread_delta <= thread_delta_limit and memory_delta_kb <= memory_delta_kb_limit
        return {
            "healthy": healthy,
            "thread_delta_limit": thread_delta_limit,
            "memory_delta_kb_limit": memory_delta_kb_limit,
            "baseline": baseline.to_dict(),
            "current": current.to_dict(),
            "delta": {
                "active_threads": thread_delta,
                "tracemalloc_current_kb": memory_delta_kb,
            },
        }

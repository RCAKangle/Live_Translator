from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.backend.app.main import create_app


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run runtime stability soak for session pipeline.")
    parser.add_argument("--duration-seconds", type=int, default=60)
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--poll-interval-seconds", type=float, default=0.5)
    parser.add_argument("--thread-delta-limit", type=int, default=4)
    parser.add_argument("--memory-delta-kb-limit", type=int, default=51_200)
    parser.add_argument(
        "--report-file",
        type=Path,
        default=Path("dev_artifacts") / "manual_tests" / "results" / "stage8_step2_short_report.json",
    )
    return parser.parse_args()


def _request_ok(response, endpoint: str) -> dict[str, object]:  # noqa: ANN001
    if response.status_code != 200:
        raise RuntimeError(f"{endpoint} failed with status {response.status_code}: {response.text}")
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError(f"{endpoint} response is not a JSON object")
    return payload


def run() -> int:
    args = _parse_args()
    if args.duration_seconds <= 0:
        raise ValueError("duration_seconds must be > 0")
    if args.batch_size <= 0:
        raise ValueError("batch_size must be > 0")
    if args.poll_interval_seconds < 0:
        raise ValueError("poll_interval_seconds must be >= 0")
    if args.thread_delta_limit < 0:
        raise ValueError("thread_delta_limit must be >= 0")
    if args.memory_delta_kb_limit < 0:
        raise ValueError("memory_delta_kb_limit must be >= 0")

    report_file: Path = args.report_file
    report_file.parent.mkdir(parents=True, exist_ok=True)

    workspace_root = Path("dev_artifacts") / "cache" / "soak_workspace" / f"run_{uuid.uuid4().hex}"
    config_path = workspace_root / "runtime" / "config" / "app_config.json"
    workspace_root.mkdir(parents=True, exist_ok=True)

    started_at = time.time_ns() // 1_000_000
    unhealthy_seen = False
    operations = 0
    session_rotations = 0
    worst_thread_delta = -10**9
    worst_memory_delta_kb = -10**9

    app = create_app(config_path=config_path)
    with TestClient(app) as client:
        _request_ok(client.post("/api/metrics/runtime-stability/reset"), "/api/metrics/runtime-stability/reset")
        _request_ok(client.post("/api/session/start"), "/api/session/start")
        deadline = time.monotonic() + args.duration_seconds

        while time.monotonic() < deadline:
            for _ in range(args.batch_size):
                now_ms = time.time_ns() // 1_000_000
                payload = _request_ok(
                    client.post(
                        "/api/session/entries/mock",
                        params={
                            "source_text": f"soak-source-{operations}",
                            "translated_text": f"soak-translated-{operations}",
                            "status": "translated",
                            "audio_input_at_ms": now_ms - 200,
                        },
                    ),
                    "/api/session/entries/mock",
                )
                if "entry_id" not in payload:
                    raise RuntimeError("mock entry response missing entry_id")
                operations += 1

            report = _request_ok(
                client.get(
                    "/api/metrics/runtime-stability",
                    params={
                        "thread_delta_limit": args.thread_delta_limit,
                        "memory_delta_kb_limit": args.memory_delta_kb_limit,
                    },
                ),
                "/api/metrics/runtime-stability",
            )
            delta = report.get("delta", {})
            thread_delta = int(delta.get("active_threads", 0))
            memory_delta_kb = int(delta.get("tracemalloc_current_kb", 0))
            worst_thread_delta = max(worst_thread_delta, thread_delta)
            worst_memory_delta_kb = max(worst_memory_delta_kb, memory_delta_kb)
            if not bool(report.get("healthy", False)):
                unhealthy_seen = True

            if operations > 0 and operations % 2000 == 0:
                _request_ok(client.post("/api/session/stop"), "/api/session/stop")
                _request_ok(client.post("/api/session/start"), "/api/session/start")
                session_rotations += 1

            if args.poll_interval_seconds > 0:
                time.sleep(args.poll_interval_seconds)

        _request_ok(client.post("/api/session/stop"), "/api/session/stop")
        final_report = _request_ok(
            client.get(
                "/api/metrics/runtime-stability",
                params={
                    "thread_delta_limit": args.thread_delta_limit,
                    "memory_delta_kb_limit": args.memory_delta_kb_limit,
                },
            ),
            "/api/metrics/runtime-stability",
        )

    finished_at = time.time_ns() // 1_000_000
    summary = {
        "started_at_ms": started_at,
        "finished_at_ms": finished_at,
        "elapsed_seconds": round((finished_at - started_at) / 1000, 2),
        "duration_seconds_requested": args.duration_seconds,
        "operations": operations,
        "session_rotations": session_rotations,
        "limits": {
            "thread_delta_limit": args.thread_delta_limit,
            "memory_delta_kb_limit": args.memory_delta_kb_limit,
        },
        "worst_delta": {
            "active_threads": worst_thread_delta,
            "tracemalloc_current_kb": worst_memory_delta_kb,
        },
        "final_report": final_report,
        "healthy": bool(final_report.get("healthy", False)) and not unhealthy_seen,
        "unhealthy_seen_during_run": unhealthy_seen,
    }
    report_file.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(workspace_root, ignore_errors=True)

    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["healthy"] else 1


if __name__ == "__main__":
    raise SystemExit(run())

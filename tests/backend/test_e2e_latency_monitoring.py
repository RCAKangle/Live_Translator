import shutil
import time
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class E2ELatencyMonitoringTests(unittest.TestCase):
    @contextmanager
    def workspace_temp_dir(self):
        base_dir = Path("tests") / ".tmp"
        base_dir.mkdir(parents=True, exist_ok=True)
        case_dir = base_dir / f"case_{uuid.uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        try:
            yield case_dir
        finally:
            shutil.rmtree(case_dir, ignore_errors=True)

    def test_record_and_snapshot_latency_metrics(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post(
                    "/api/metrics/e2e-latency/record",
                    params={
                        "audio_input_at_ms": 1_000,
                        "displayed_at_ms": 1_120,
                        "session_id": "s-1",
                        "segment_id": "seg-1",
                    },
                )
                client.post(
                    "/api/metrics/e2e-latency/record",
                    params={
                        "audio_input_at_ms": 2_000,
                        "displayed_at_ms": 2_450,
                        "session_id": "s-1",
                        "segment_id": "seg-2",
                    },
                )
                client.post(
                    "/api/metrics/e2e-latency/record",
                    params={
                        "audio_input_at_ms": 3_000,
                        "displayed_at_ms": 3_800,
                        "session_id": "s-1",
                        "segment_id": "seg-3",
                    },
                )
                response = client.get("/api/metrics/e2e-latency", params={"window": 10, "recent_limit": 3})
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            metrics = payload["metrics"]
            self.assertEqual(metrics["total_samples"], 3)
            self.assertEqual(metrics["window_samples"], 3)
            self.assertEqual(metrics["min_latency_ms"], 120)
            self.assertEqual(metrics["max_latency_ms"], 800)
            self.assertEqual(metrics["avg_latency_ms"], 456.67)
            self.assertEqual(metrics["p50_latency_ms"], 450)
            self.assertEqual(metrics["p95_latency_ms"], 800)
            self.assertEqual(metrics["last_latency_ms"], 800)
            self.assertEqual(len(payload["recent"]), 3)

    def test_append_mock_translated_entry_auto_records_latency(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                now_ms = time.time_ns() // 1_000_000
                append_response = client.post(
                    "/api/session/entries/mock",
                    params={
                        "source_text": "hello",
                        "translated_text": "你好",
                        "status": "translated",
                        "audio_input_at_ms": now_ms - 250,
                    },
                )
                metrics_response = client.get("/api/metrics/e2e-latency")
            self.assertEqual(append_response.status_code, 200)
            append_payload = append_response.json()
            self.assertIn("e2e_latency_ms", append_payload)
            self.assertGreaterEqual(int(append_payload["e2e_latency_ms"]), 0)
            self.assertEqual(metrics_response.status_code, 200)
            metrics_payload = metrics_response.json()
            self.assertEqual(metrics_payload["metrics"]["total_samples"], 1)

    def test_reset_clears_metrics_samples(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post(
                    "/api/metrics/e2e-latency/record",
                    params={"audio_input_at_ms": 10, "displayed_at_ms": 30},
                )
                reset = client.post("/api/metrics/e2e-latency/reset")
                snapshot = client.get("/api/metrics/e2e-latency")
            self.assertEqual(reset.status_code, 200)
            self.assertEqual(reset.json()["state"], "reset")
            self.assertEqual(reset.json()["removed_samples"], 1)
            self.assertEqual(snapshot.status_code, 200)
            self.assertEqual(snapshot.json()["metrics"]["total_samples"], 0)
            self.assertEqual(snapshot.json()["recent"], [])

    def test_rejects_invalid_latency_record_range(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.post(
                    "/api/metrics/e2e-latency/record",
                    params={"audio_input_at_ms": 1000, "displayed_at_ms": 999},
                )
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")

    def test_rejects_invalid_snapshot_window(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.get("/api/metrics/e2e-latency", params={"window": 0})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

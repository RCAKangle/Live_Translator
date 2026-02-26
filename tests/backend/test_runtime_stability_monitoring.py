import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class RuntimeStabilityMonitoringTests(unittest.TestCase):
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

    def test_runtime_stability_metrics_contains_baseline_current_and_delta(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                response = client.get("/api/metrics/runtime-stability")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertIn("healthy", payload)
            self.assertIn("baseline", payload)
            self.assertIn("current", payload)
            self.assertIn("delta", payload)
            self.assertIn("active_threads", payload["current"])
            self.assertIn("tracemalloc_current_kb", payload["current"])

    def test_runtime_stability_reset_rebuilds_baseline(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                for idx in range(30):
                    client.post(
                        "/api/session/entries/mock",
                        params={"source_text": f"line-{idx}", "translated_text": f"行-{idx}"},
                    )
                reset = client.post("/api/metrics/runtime-stability/reset")
                report = client.get("/api/metrics/runtime-stability")
            self.assertEqual(reset.status_code, 200)
            self.assertEqual(reset.json()["state"], "baseline_reset")
            self.assertEqual(report.status_code, 200)
            payload = report.json()
            self.assertLessEqual(abs(int(payload["delta"]["active_threads"])), 1)

    def test_runtime_stability_report_stays_healthy_after_session_churn(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/metrics/runtime-stability/reset")
                for cycle in range(4):
                    client.post("/api/session/start")
                    for idx in range(120):
                        client.post(
                            "/api/session/entries/mock",
                            params={
                                "source_text": f"cycle-{cycle}-line-{idx}",
                                "translated_text": f"周期-{cycle}-行-{idx}",
                            },
                        )
                    client.post("/api/session/clear")
                    client.post("/api/session/stop")
                response = client.get(
                    "/api/metrics/runtime-stability",
                    params={"thread_delta_limit": 2, "memory_delta_kb_limit": 65_536},
                )
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertTrue(payload["healthy"])
            self.assertLessEqual(payload["delta"]["active_threads"], 2)

    def test_runtime_stability_rejects_invalid_limits(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.get(
                    "/api/metrics/runtime-stability",
                    params={"thread_delta_limit": -1},
                )
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

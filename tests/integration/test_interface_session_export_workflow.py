import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class InterfaceSessionExportWorkflowIntegrationTests(unittest.TestCase):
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

    def test_interface_endpoints_return_contract_fields(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                health = client.get("/health")
                runtime = client.get("/api/runtime/mode")
                e2e = client.get("/api/metrics/e2e-latency")
                stability = client.get("/api/metrics/runtime-stability")
                config_payload = client.get("/api/config")

            self.assertEqual(health.status_code, 200)
            self.assertEqual(runtime.status_code, 200)
            self.assertEqual(e2e.status_code, 200)
            self.assertEqual(stability.status_code, 200)
            self.assertEqual(config_payload.status_code, 200)

            self.assertIn("execution_mode", health.json())
            self.assertIn("local_guidance", runtime.json())
            self.assertIn("metrics", e2e.json())
            self.assertIn("healthy", stability.json())
            self.assertIn("asr_provider", config_payload.json())

    def test_session_pause_resume_incremental_and_export_workflow(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            app = create_app(config_path=config_path)

            with TestClient(app) as client:
                started = client.post("/api/session/start").json()
                self.assertEqual(started["state"], "running")

                first = client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "hello one", "translated_text": "你好一"},
                ).json()
                self.assertEqual(first["entry_id"], 1)

                paused = client.post("/api/session/pause").json()
                self.assertEqual(paused["state"], "paused")

                resumed = client.post("/api/session/start").json()
                self.assertEqual(resumed["message"], "resumed")

                second = client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "hello two", "translated_text": "你好二"},
                ).json()
                self.assertEqual(second["entry_id"], 2)

                incremental = client.get("/api/session/entries", params={"since_entry_id": 1, "limit": 10}).json()
                self.assertEqual(incremental["count"], 1)
                self.assertEqual(incremental["entries"][0]["entry_id"], 2)

                stopped = client.post("/api/session/stop").json()
                self.assertEqual(stopped["state"], "stopped")
                self.assertIsNotNone(stopped["journal_path"])
                self.assertIsNotNone(stopped["auto_export_path"])
                self.assertTrue(Path(stopped["journal_path"]).exists())
                self.assertTrue(Path(stopped["auto_export_path"]).exists())

                manual = client.post("/api/session/export/txt").json()
                self.assertEqual(manual["state"], "exported")
                self.assertTrue(Path(manual["output_path"]).exists())

            persisted = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertIn("export", persisted)
            self.assertTrue(persisted["export"]["auto_save"])

    def test_export_interface_rejects_invalid_output_name(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                client.post("/api/session/start")
                client.post(
                    "/api/session/entries/mock",
                    params={"source_text": "line", "translated_text": "行"},
                )
                client.post("/api/session/stop")
                bad = client.post(
                    "/api/session/export/txt",
                    params={"output_name": "..\\bad\\name.txt"},
                )
            self.assertEqual(bad.status_code, 400)
            self.assertEqual(bad.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()

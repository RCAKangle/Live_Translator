import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app


class SessionCacheIndexingTests(unittest.TestCase):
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

    def test_entries_are_time_ordered_with_index_snapshot(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                client.post("/api/session/entries/mock", params={"source_text": "line-1"})
                client.post("/api/session/entries/mock", params={"source_text": "line-2"})
                client.post("/api/session/entries/mock", params={"source_text": "line-3"})

                response = client.get("/api/session/entries")
                self.assertEqual(response.status_code, 200)
                payload = response.json()

                self.assertEqual(payload["count"], 3)
                self.assertFalse(payload["has_more"])
                self.assertEqual([item["entry_id"] for item in payload["entries"]], [1, 2, 3])
                self.assertEqual([item["source_text"] for item in payload["entries"]], ["line-1", "line-2", "line-3"])
                self.assertEqual(payload["index"]["count"], 3)
                self.assertEqual(payload["index"]["first_entry_id"], 1)
                self.assertEqual(payload["index"]["last_entry_id"], 3)
                self.assertEqual(payload["index"]["next_entry_id"], 4)

    def test_incremental_query_supports_since_entry_id_and_limit(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                for i in range(1, 5):
                    client.post("/api/session/entries/mock", params={"source_text": f"line-{i}"})

                incremental = client.get("/api/session/entries", params={"since_entry_id": 2, "limit": 1})
                self.assertEqual(incremental.status_code, 200)
                payload_one = incremental.json()
                self.assertEqual(payload_one["count"], 1)
                self.assertTrue(payload_one["has_more"])
                self.assertEqual(payload_one["entries"][0]["entry_id"], 3)

                remaining = client.get("/api/session/entries", params={"since_entry_id": 2, "limit": 10})
                self.assertEqual(remaining.status_code, 200)
                payload_all = remaining.json()
                self.assertEqual(payload_all["count"], 2)
                self.assertFalse(payload_all["has_more"])
                self.assertEqual([item["entry_id"] for item in payload_all["entries"]], [3, 4])

    def test_clear_resets_index_snapshot(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                client.post("/api/session/start")
                client.post("/api/session/entries/mock", params={"source_text": "line-1"})
                client.post("/api/session/clear")

                response = client.get("/api/session/entries")
                self.assertEqual(response.status_code, 200)
                payload = response.json()
                self.assertEqual(payload["count"], 0)
                self.assertEqual(payload["index"]["count"], 0)
                self.assertIsNone(payload["index"]["first_entry_id"])
                self.assertIsNone(payload["index"]["last_entry_id"])
                self.assertEqual(payload["index"]["next_entry_id"], 1)

    def test_invalid_index_query_is_rejected(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                bad_since = client.get("/api/session/entries", params={"since_entry_id": -1})
                bad_limit = client.get("/api/session/entries", params={"limit": 0})
            self.assertEqual(bad_since.status_code, 400)
            self.assertEqual(bad_since.json()["error"]["code"], "validation_failed")
            self.assertEqual(bad_limit.status_code, 400)
            self.assertEqual(bad_limit.json()["error"]["code"], "validation_failed")


if __name__ == "__main__":
    unittest.main()


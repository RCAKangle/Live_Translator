import shutil
import struct
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.app.main import create_app
from services.backend.audio.status import AudioInputStatusTracker


def build_pcm16(samples: list[int]) -> bytes:
    return b"".join(struct.pack("<h", sample) for sample in samples)


class AudioInputStatusTests(unittest.TestCase):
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

    def test_status_tracker_updates_capture_and_activity(self) -> None:
        tracker = AudioInputStatusTracker(source="system_loopback")
        self.assertFalse(tracker.snapshot().capturing)

        tracker.set_capturing(True)
        tracker.ingest_pcm(build_pcm16([0, 5000, -5000, 12000, -12000]))
        snapshot = tracker.snapshot()

        self.assertTrue(snapshot.capturing)
        self.assertGreater(snapshot.activity_level, 0.0)
        self.assertGreater(snapshot.peak_level, 0.0)
        self.assertLessEqual(snapshot.peak_level, 1.0)

    def test_status_endpoint_reflects_source_and_session_state(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app) as client:
                initial = client.get("/api/audio/status").json()
                self.assertEqual(initial["source"], "system_loopback")
                self.assertFalse(initial["capturing"])

                client.post("/api/session/start")
                started = client.get("/api/audio/status").json()
                self.assertTrue(started["capturing"])

                client.post("/api/session/stop")
                stopped = client.get("/api/audio/status").json()
                self.assertFalse(stopped["capturing"])

    def test_status_endpoint_shows_activity_after_pcm_ingest(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            app.state.audio_status_tracker.ingest_pcm(build_pcm16([0, 0, 20000, -20000]))

            with TestClient(app) as client:
                payload = client.get("/api/audio/status").json()

            self.assertGreater(payload["peak_level"], 0.0)
            self.assertGreater(payload["activity_level"], 0.0)


if __name__ == "__main__":
    unittest.main()


import json
import logging
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from services.backend.observability.logging import configure_backend_logging


class LoggingStandardIntegrationTests(unittest.TestCase):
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

    def test_logging_creates_json_lines_and_rotates(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            log_dir = temp_dir / "runtime" / "logs"
            logger = configure_backend_logging(
                log_dir=log_dir,
                logger_name="live_translator_test",
                max_bytes=512,
                backup_count=1,
            )
            self.assertTrue((log_dir / "backend.log").exists())

            for index in range(120):
                logger.info(
                    "log-line-%s",
                    index,
                    extra={"event": "rotation_test", "request_id": f"r-{index}"},
                )

            for handler in logger.handlers:
                handler.flush()

            log_file = log_dir / "backend.log"
            rotated_file = log_dir / "backend.log.1"
            self.assertTrue(log_file.exists())
            self.assertTrue(rotated_file.exists())

            first_line = log_file.read_text(encoding="utf-8").splitlines()[0]
            payload = json.loads(first_line)
            self.assertEqual(payload["logger"], "live_translator_test")
            self.assertIn("timestamp", payload)
            self.assertIn("level", payload)
            self.assertIn("message", payload)

            test_logger = logging.getLogger("live_translator_test")
            for handler in list(test_logger.handlers):
                handler.close()
                test_logger.removeHandler(handler)


if __name__ == "__main__":
    unittest.main()

import shutil
import socket
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from apps.desktop.mock_shell import DesktopShell


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class DesktopShellIntegrationTests(unittest.TestCase):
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

    def test_shell_can_launch_backend_and_control_mock_session(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            port = _find_free_port()
            shell = DesktopShell(
                backend_host="127.0.0.1",
                backend_port=port,
                config_path=config_path,
                startup_timeout_seconds=12.0,
            )

            try:
                shell.start()
                health = shell.health()
                self.assertEqual(health["status"], "ok")
                self.assertEqual(health["config_path"], str(config_path))

                started = shell.start_session()
                self.assertTrue(started["running"])
                self.assertEqual(started["state"], "running")

                stopped = shell.stop_session()
                self.assertFalse(stopped["running"])
                self.assertEqual(stopped["state"], "stopped")
            finally:
                shell.stop()


if __name__ == "__main__":
    unittest.main()


import shutil
import unittest
import uuid
from pathlib import Path

from apps.desktop import tauri_sidecar


class TauriSidecarTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"tauri_sidecar_{uuid.uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir.resolve()

    def test_prepare_runtime_environment_handles_first_launch_missing_parent(self) -> None:
        temp_dir = self._workspace_temp_dir()
        original_cwd = Path.cwd()
        try:
            runtime_root = temp_dir / "missing_parent" / "runtime"
            self.assertFalse(runtime_root.parent.exists())

            tauri_sidecar.prepare_runtime_environment(runtime_root)

            self.assertTrue((runtime_root / "config").exists())
            self.assertTrue((runtime_root / "logs").exists())
            self.assertTrue((runtime_root / "exports" / "txt").exists())
            self.assertTrue((runtime_root / "exports" / "sessions").exists())
            self.assertEqual(Path.cwd().resolve(), runtime_root.parent.resolve())
        finally:
            # Avoid leaking cwd changes across tests.
            try:
                tauri_sidecar.os.chdir(original_cwd)
            except Exception:
                pass
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

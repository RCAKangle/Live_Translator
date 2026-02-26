import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from apps.desktop import portable_app


class PortableAppTests(unittest.TestCase):
    @contextmanager
    def temp_dir(self):
        base_dir = Path("tests") / ".tmp"
        base_dir.mkdir(parents=True, exist_ok=True)
        case_dir = base_dir / f"portable_{uuid.uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        try:
            yield case_dir
        finally:
            shutil.rmtree(case_dir, ignore_errors=True)

    def test_resolve_config_path_supports_relative_and_absolute(self) -> None:
        with self.temp_dir() as app_root:
            runtime_root = portable_app.resolve_runtime_root(app_root, "runtime")
            relative = portable_app.resolve_config_path(app_root, runtime_root, "runtime/config/app_config.json")
            absolute = portable_app.resolve_config_path(
                app_root,
                runtime_root,
                str((app_root / "custom.json").resolve()),
            )
            default = portable_app.resolve_config_path(app_root, runtime_root, "")

        self.assertEqual(relative, app_root / "runtime" / "config" / "app_config.json")
        self.assertEqual(absolute, (app_root / "custom.json").resolve())
        self.assertEqual(default, app_root / "runtime" / "config" / "app_config.json")

    def test_ensure_runtime_layout_creates_required_directories(self) -> None:
        with self.temp_dir() as app_root:
            runtime_root = app_root / "runtime"
            portable_app.ensure_runtime_layout(runtime_root)
            required = [
                runtime_root / "config",
                runtime_root / "logs",
                runtime_root / "exports" / "txt",
                runtime_root / "exports" / "sessions",
            ]
            for directory in required:
                self.assertTrue(directory.exists(), msg=f"missing directory: {directory}")

    def test_resolve_runtime_root_supports_relative_and_absolute(self) -> None:
        with self.temp_dir() as app_root:
            relative = portable_app.resolve_runtime_root(app_root, "portable_runtime")
            absolute = portable_app.resolve_runtime_root(
                app_root,
                str((app_root / "runtime_abs").resolve()),
            )
            default = portable_app.resolve_runtime_root(app_root, "")

        self.assertEqual(relative, app_root / "portable_runtime")
        self.assertEqual(absolute, (app_root / "runtime_abs").resolve())
        self.assertEqual(default, app_root / "runtime")

    def test_resolve_app_root_prefers_executable_parent_in_frozen_mode(self) -> None:
        fake_exe = Path("D:/portable/LiveTranslator/LiveTranslator.exe")
        with patch.object(portable_app.sys, "frozen", True, create=True):
            with patch.object(portable_app.sys, "executable", str(fake_exe)):
                root = portable_app.resolve_app_root()
        self.assertEqual(root, fake_exe.parent.resolve())


if __name__ == "__main__":
    unittest.main()

import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from services.backend.config import AppConfig, ConfigError, ConfigManager
from services.backend.config.schema import ExecutionMode


class ConfigManagerTests(unittest.TestCase):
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

    def test_load_creates_default_config_when_missing(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            manager = ConfigManager(config_path)

            config = manager.load()

            self.assertTrue(config_path.exists())
            self.assertEqual(config.execution_mode, ExecutionMode.API)
            self.assertEqual(config.audio.sample_rate, 16000)

    def test_save_and_load_round_trip(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "runtime" / "config" / "app_config.json"
            manager = ConfigManager(config_path)
            config = manager.load()
            config.languages.target_language = "en-US"
            manager.save(config)

            reloaded = manager.load()

            self.assertEqual(reloaded.languages.target_language, "en-US")
            self.assertEqual(reloaded.export.directory, "runtime/exports")

    def test_invalid_json_returns_readable_error(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "app_config.json"
            config_path.write_text("{ invalid json", encoding="utf-8")
            manager = ConfigManager(config_path)

            with self.assertRaises(ConfigError) as context:
                manager.load()

            self.assertIn("Config JSON is invalid", str(context.exception))

    def test_invalid_config_field_returns_readable_error(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "app_config.json"
            config_path.write_text(
                """
{
  "audio": {
    "source": "system_loopback",
    "sample_rate": 12345,
    "channels": 1
  }
}
""".strip(),
                encoding="utf-8",
            )
            manager = ConfigManager(config_path)

            with self.assertRaises(ConfigError) as context:
                manager.load()

            self.assertIn("audio.sample_rate", str(context.exception))

    def test_runtime_validation_requires_api_key_in_api_mode(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "app_config.json"
            manager = ConfigManager(config_path)
            config = manager.load()

            with self.assertRaises(ConfigError) as context:
                manager.validate_runtime_ready(config)

            self.assertIn("api_key is required", str(context.exception))

    def test_runtime_validation_requires_ollama_in_local_mode(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "app_config.json"
            manager = ConfigManager(config_path)
            config: AppConfig = manager.load()
            config.execution_mode = ExecutionMode.LOCAL

            with self.assertRaises(ConfigError) as context:
                manager.validate_runtime_ready(config)

            self.assertIn("must be 'ollama'", str(context.exception))

    def test_invalid_retry_attempts_returns_readable_error(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            config_path = temp_dir / "app_config.json"
            config_path.write_text(
                """
{
  "asr_provider": {
    "kind": "openai_compatible",
    "model": "gpt-4o-mini-transcribe",
    "base_url": "https://api.openai.com/v1",
    "timeout_seconds": 30,
    "retry_attempts": -1
  }
}
""".strip(),
                encoding="utf-8",
            )
            manager = ConfigManager(config_path)

            with self.assertRaises(ConfigError) as context:
                manager.load()

            self.assertIn("retry_attempts", str(context.exception))


if __name__ == "__main__":
    unittest.main()

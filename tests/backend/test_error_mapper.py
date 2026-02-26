import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from packages.contracts import ContractError, ErrorCode
from services.backend.app.main import create_app
from services.backend.errors.mapper import ErrorSeverity, map_exception_to_user_error


class ErrorMapperTests(unittest.TestCase):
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

    def test_contract_error_maps_to_clear_user_prompt(self) -> None:
        exc = ContractError(ErrorCode.AUTH_INVALID, "invalid api key", retriable=False)

        payload = map_exception_to_user_error(exc)

        self.assertEqual(payload.code, ErrorCode.AUTH_INVALID)
        self.assertEqual(payload.http_status, 401)
        self.assertEqual(payload.severity, ErrorSeverity.WARNING)
        self.assertIn("API", payload.user_message)
        self.assertFalse(payload.retriable)

    def test_unknown_exception_maps_to_internal_error(self) -> None:
        payload = map_exception_to_user_error(RuntimeError("boom"))

        self.assertEqual(payload.code, ErrorCode.INTERNAL_ERROR)
        self.assertEqual(payload.http_status, 500)
        self.assertEqual(payload.severity, ErrorSeverity.ERROR)
        self.assertIn("内部错误", payload.user_message)

    def test_app_exception_handler_returns_mapped_payload(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.get("/api/error/demo?kind=auth")

            self.assertEqual(response.status_code, 401)
            payload = response.json()
            self.assertEqual(payload["error"]["code"], ErrorCode.AUTH_INVALID.value)
            self.assertIn("API", payload["error"]["user_message"])

    def test_app_exception_handler_includes_rate_limit_hint(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            app = create_app(config_path=temp_dir / "runtime" / "config" / "app_config.json")
            with TestClient(app, raise_server_exceptions=False) as client:
                response = client.get("/api/error/demo?kind=rate_limit")

            self.assertEqual(response.status_code, 503)
            payload = response.json()
            self.assertEqual(payload["error"]["code"], ErrorCode.NETWORK_UNAVAILABLE.value)
            self.assertIn("rate limit", payload["error"]["user_message"].lower())


if __name__ == "__main__":
    unittest.main()

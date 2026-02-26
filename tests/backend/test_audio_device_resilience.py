import unittest

from packages.contracts import ContractError, ErrorCode
from services.backend.audio.loopback import WASAPILoopbackCapture


class FlakyStream:
    def __init__(self, payload: bytes, fail_read_times: int = 0) -> None:
        self.payload = payload
        self.fail_read_times = fail_read_times
        self.closed = False
        self.stopped = False

    def read(self, num_frames: int, exception_on_overflow: bool = False) -> bytes:
        if self.fail_read_times > 0:
            self.fail_read_times -= 1
            raise RuntimeError("device disconnected")
        return self.payload

    def stop_stream(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


class FakeBackend:
    def __init__(self, stream: FlakyStream | None = None, open_error: Exception | None = None) -> None:
        self.stream = stream
        self.open_error = open_error
        self.closed = False

    def open_stream(self, *, sample_rate: int, channels: int, frames_per_buffer: int):
        if self.open_error is not None:
            raise self.open_error
        if self.stream is None:
            raise RuntimeError("missing stream")
        return self.stream

    def close(self) -> None:
        self.closed = True


class DeviceResilienceTests(unittest.TestCase):
    def test_read_failure_can_reconnect_and_recover(self) -> None:
        backend1 = FakeBackend(stream=FlakyStream(b"bad", fail_read_times=1))
        backend2 = FakeBackend(stream=FlakyStream(b"good", fail_read_times=0))
        backends = [backend1, backend2]

        capture = WASAPILoopbackCapture(
            session_id="s-1",
            backend_factory=lambda: backends.pop(0),
            auto_reconnect=True,
            max_reconnect_attempts=2,
            reconnect_backoff_seconds=0.0,
        )
        capture.start()

        first_read = capture.read_frame()
        second_read = capture.read_frame()

        self.assertIsNone(first_read)
        self.assertIsNotNone(second_read)
        assert second_read is not None
        self.assertEqual(second_read.pcm_bytes, b"good")

    def test_permission_denied_reports_hint_without_retry(self) -> None:
        capture = WASAPILoopbackCapture(
            session_id="s-1",
            backend_factory=lambda: (_ for _ in ()).throw(PermissionError("Access is denied")),
            auto_reconnect=True,
            max_reconnect_attempts=3,
        )

        with self.assertRaises(ContractError) as context:
            capture.start()

        exc = context.exception
        self.assertEqual(exc.code, ErrorCode.AUDIO_DEVICE_UNAVAILABLE)
        self.assertFalse(exc.retriable)
        self.assertIn("hint", exc.details)

    def test_reconnect_exhaustion_surfaces_attempt_context(self) -> None:
        backend1 = FakeBackend(stream=FlakyStream(b"bad", fail_read_times=1))
        backend2 = FakeBackend(open_error=RuntimeError("device unplugged"))
        backends = [backend1, backend2]

        capture = WASAPILoopbackCapture(
            session_id="s-2",
            backend_factory=lambda: backends.pop(0),
            auto_reconnect=True,
            max_reconnect_attempts=1,
            reconnect_backoff_seconds=0.0,
        )
        capture.start()

        with self.assertRaises(ContractError) as context:
            capture.read_frame()

        exc = context.exception
        self.assertEqual(exc.code, ErrorCode.AUDIO_DEVICE_UNAVAILABLE)
        self.assertEqual(exc.details.get("reconnect_attempts"), 1)


if __name__ == "__main__":
    unittest.main()


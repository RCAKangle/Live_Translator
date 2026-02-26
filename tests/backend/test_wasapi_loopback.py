import unittest
from unittest import mock

from packages.contracts import AudioCapture, ContractError, ErrorCode
from services.backend.audio.loopback import WASAPILoopbackCapture


class FakeLoopbackStream:
    def __init__(self, payload: bytes = b"\x01\x02\x03\x04") -> None:
        self._payload = payload
        self.closed = False
        self.stopped = False
        self.raise_on_read = False

    def read(self, num_frames: int, exception_on_overflow: bool = False) -> bytes:
        if self.raise_on_read:
            raise RuntimeError("stream read failed")
        return self._payload

    def stop_stream(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


class FakeLoopbackBackend:
    def __init__(self, stream: FakeLoopbackStream | None = None) -> None:
        self.stream = stream or FakeLoopbackStream()
        self.closed = False

    def open_stream(self, *, sample_rate: int, channels: int, frames_per_buffer: int):
        return self.stream

    def close(self) -> None:
        self.closed = True


class WASAPILoopbackTests(unittest.TestCase):
    def test_capture_implements_audio_capture_contract(self) -> None:
        capture = WASAPILoopbackCapture(
            session_id="s-1",
            backend_factory=lambda: FakeLoopbackBackend(),
        )
        self.assertIsInstance(capture, AudioCapture)

    def test_start_read_stop_happy_path(self) -> None:
        backend = FakeLoopbackBackend(FakeLoopbackStream(b"\x11\x22\x33\x44"))
        capture = WASAPILoopbackCapture(
            session_id="s-1",
            sample_rate=16000,
            channels=1,
            frames_per_buffer=1600,
            backend_factory=lambda: backend,
        )

        capture.start()
        frame = capture.read_frame()
        self.assertIsNotNone(frame)
        assert frame is not None
        self.assertEqual(frame.session_id, "s-1")
        self.assertEqual(frame.sequence_id, 1)
        self.assertEqual(frame.sample_rate, 16000)
        self.assertEqual(frame.channels, 1)
        self.assertEqual(frame.pcm_bytes, b"\x11\x22\x33\x44")

        capture.stop()
        self.assertTrue(backend.closed)
        self.assertTrue(backend.stream.stopped)
        self.assertTrue(backend.stream.closed)

    def test_start_raises_typed_error_when_backend_unavailable(self) -> None:
        capture = WASAPILoopbackCapture(
            session_id="s-1",
            backend_factory=lambda: (_ for _ in ()).throw(RuntimeError("missing backend")),
        )

        with self.assertRaises(ContractError) as context:
            capture.start()

        self.assertEqual(context.exception.code, ErrorCode.AUDIO_DEVICE_UNAVAILABLE)

    def test_read_raises_typed_error_on_stream_failure(self) -> None:
        stream = FakeLoopbackStream()
        stream.raise_on_read = True
        backend = FakeLoopbackBackend(stream)
        capture = WASAPILoopbackCapture(
            session_id="s-1",
            backend_factory=lambda: backend,
            auto_reconnect=False,
        )
        capture.start()

        with self.assertRaises(ContractError) as context:
            capture.read_frame()

        self.assertEqual(context.exception.code, ErrorCode.AUDIO_DEVICE_UNAVAILABLE)

    def test_missing_dependency_is_mapped_to_typed_error(self) -> None:
        capture = WASAPILoopbackCapture(session_id="s-1")
        with mock.patch(
            "services.backend.audio.loopback.build_default_loopback_backend",
            side_effect=RuntimeError("PyAudioWPatch missing"),
        ):
            with self.assertRaises(ContractError) as context:
                capture.start()

        self.assertEqual(context.exception.code, ErrorCode.AUDIO_DEVICE_UNAVAILABLE)


if __name__ == "__main__":
    unittest.main()

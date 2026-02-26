from __future__ import annotations

import platform
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

from packages.contracts import AudioFrame, ContractError, ErrorCode


class LoopbackStream(Protocol):
    def read(self, num_frames: int, exception_on_overflow: bool = False) -> bytes:
        ...

    def stop_stream(self) -> None:
        ...

    def close(self) -> None:
        ...


class LoopbackBackend(Protocol):
    def open_stream(
        self, *, sample_rate: int, channels: int, frames_per_buffer: int
    ) -> LoopbackStream:
        ...

    def close(self) -> None:
        ...


class _PyAudioLoopbackBackend:
    def __init__(self, pyaudio_module) -> None:
        self._module = pyaudio_module
        self._pa = pyaudio_module.PyAudio()
        self.device_sample_rate: int | None = None
        self.device_channels: int | None = None

    def _default_device_info(self) -> dict:
        if hasattr(self._pa, "get_default_wasapi_loopback"):
            info = self._pa.get_default_wasapi_loopback()
            if isinstance(info, dict) and "index" in info:
                return info
        info = self._pa.get_default_output_device_info()
        if not isinstance(info, dict) or "index" not in info:
            raise RuntimeError("No default output device found")
        return info

    def open_stream(
        self, *, sample_rate: int, channels: int, frames_per_buffer: int
    ) -> LoopbackStream:
        device_info = self._default_device_info()
        device_index = int(device_info["index"])
        # WASAPI loopback requires the device's native sample rate.
        native_rate = int(device_info.get("defaultSampleRate", sample_rate))
        native_channels = int(device_info.get("maxInputChannels", 0))
        if native_channels <= 0:
            native_channels = int(device_info.get("maxOutputChannels", channels))
        if native_channels <= 0:
            native_channels = channels

        self.device_sample_rate = native_rate
        self.device_channels = native_channels

        fmt = getattr(self._module, "paInt16", None)
        if fmt is None:
            raise RuntimeError("PyAudio module does not expose paInt16")

        # Scale frames_per_buffer to match native rate
        native_frames_per_buffer = int(frames_per_buffer * native_rate / sample_rate) if sample_rate > 0 else frames_per_buffer

        kwargs = {
            "format": fmt,
            "channels": native_channels,
            "rate": native_rate,
            "input": True,
            "frames_per_buffer": native_frames_per_buffer,
            "input_device_index": device_index,
        }
        try:
            return self._pa.open(**kwargs, as_loopback=True)
        except TypeError:
            # Fallback for backends that don't need explicit as_loopback.
            return self._pa.open(**kwargs)

    def close(self) -> None:
        self._pa.terminate()


def build_default_loopback_backend() -> LoopbackBackend:
    if platform.system() != "Windows":
        raise RuntimeError("WASAPI loopback capture is only available on Windows")
    try:
        import pyaudiowpatch as pyaudio  # type: ignore
    except Exception as exc:
        raise RuntimeError("PyAudioWPatch is required for WASAPI loopback capture") from exc
    return _PyAudioLoopbackBackend(pyaudio)


def _looks_like_permission_error(exc: Exception) -> bool:
    message = str(exc).lower()
    indicators = ("access is denied", "permission denied", "unauthorized", "拒绝访问", "权限")
    return any(token in message for token in indicators)


@dataclass(slots=True)
class WASAPILoopbackCapture:
    session_id: str
    sample_rate: int = 16000
    channels: int = 1
    frames_per_buffer: int = 1600
    auto_reconnect: bool = True
    max_reconnect_attempts: int = 2
    reconnect_backoff_seconds: float = 0.1
    backend_factory: Callable[[], LoopbackBackend] = build_default_loopback_backend
    _sequence_id: int = field(init=False, default=0)
    _running: bool = field(init=False, default=False)
    _backend: LoopbackBackend | None = field(init=False, default=None)
    _stream: LoopbackStream | None = field(init=False, default=None)
    _reconnect_attempts: int = field(init=False, default=0)
    _device_sample_rate: int = field(init=False, default=0)
    _device_channels: int = field(init=False, default=0)
    _native_frames_per_buffer: int = field(init=False, default=0)

    @property
    def device_sample_rate(self) -> int:
        return self._device_sample_rate or self.sample_rate

    @property
    def device_channels(self) -> int:
        return self._device_channels or self.channels

    def _build_audio_device_error(self, operation: str, exc: Exception) -> ContractError:
        details: dict[str, object] = {
            "operation": operation,
            "reason": str(exc),
        }
        retriable = True
        if _looks_like_permission_error(exc):
            details["hint"] = "请授予应用音频捕捉权限并确认系统音频设备可用。"
            retriable = False
        return ContractError(
            ErrorCode.AUDIO_DEVICE_UNAVAILABLE,
            f"Loopback capture {operation} failed",
            retriable=retriable,
            details=details,
        )

    def _open_capture_stream(self) -> None:
        self._backend = self.backend_factory()
        self._stream = self._backend.open_stream(
            sample_rate=self.sample_rate,
            channels=self.channels,
            frames_per_buffer=self.frames_per_buffer,
        )
        # Track actual device parameters (backend may override for WASAPI compatibility)
        backend = self._backend
        self._device_sample_rate = getattr(backend, 'device_sample_rate', None) or self.sample_rate
        self._device_channels = getattr(backend, 'device_channels', None) or self.channels
        self._native_frames_per_buffer = int(self.frames_per_buffer * self._device_sample_rate / self.sample_rate) if self.sample_rate > 0 else self.frames_per_buffer

    def _close_handles(self) -> None:
        stream = self._stream
        backend = self._backend
        self._stream = None
        self._backend = None

        if stream is not None:
            try:
                stream.stop_stream()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass
        if backend is not None:
            try:
                backend.close()
            except Exception:
                pass

    def start(self) -> None:
        if self._running:
            return
        try:
            self._open_capture_stream()
        except Exception as exc:
            self._close_handles()
            raise self._build_audio_device_error("start", exc) from exc
        self._reconnect_attempts = 0
        self._running = True

    def stop(self) -> None:
        self._running = False
        self._reconnect_attempts = 0
        self._close_handles()

    def _try_reconnect(self) -> None:
        self._close_handles()
        if self.reconnect_backoff_seconds > 0:
            time.sleep(self.reconnect_backoff_seconds)
        try:
            self._open_capture_stream()
        except Exception as exc:
            reconnect_error = self._build_audio_device_error("reconnect", exc)
            reconnect_error.details["reconnect_attempts"] = self._reconnect_attempts
            raise reconnect_error from exc

    def read_frame(self) -> AudioFrame | None:
        if not self._running or self._stream is None:
            return None
        read_size = self._native_frames_per_buffer or self.frames_per_buffer
        try:
            pcm_data = self._stream.read(
                read_size,
                exception_on_overflow=False,
            )
        except Exception as exc:
            read_error = self._build_audio_device_error("read", exc)
            if (
                self.auto_reconnect
                and read_error.retriable
                and self._reconnect_attempts < self.max_reconnect_attempts
            ):
                self._reconnect_attempts += 1
                self._try_reconnect()
                return None
            read_error.details["reconnect_attempts"] = self._reconnect_attempts
            raise read_error from exc

        self._sequence_id += 1
        self._reconnect_attempts = 0
        return AudioFrame(
            session_id=self.session_id,
            sequence_id=self._sequence_id,
            timestamp_ms=time.time_ns() // 1_000_000,
            sample_rate=self._device_sample_rate or self.sample_rate,
            channels=self._device_channels or self.channels,
            pcm_bytes=pcm_data,
        )

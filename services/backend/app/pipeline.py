"""Session pipeline: audio capture → ASR → translation → subtitle buffer.

Encapsulates a background thread that continuously reads system audio,
transcribes it via ASR, translates finalized segments, and appends results
to the session subtitle buffer for UI polling.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

from packages.contracts import EntryStatus, SegmentState, TranslationRequest
from services.backend.adapters import build_asr_adapter, build_translation_adapter
from services.backend.audio import (
    AudioFormatAdapter,
    AudioFrameChunker,
    AudioInputStatusTracker,
    WASAPILoopbackCapture,
)
from services.backend.config import AppConfig
from services.backend.session import SessionSubtitleBuffer
from services.backend.session.persistence import SessionRecordJournal
from services.backend.transcription import (
    ResilientAsrRunner,
    TranscriptSegmentAggregator,
)
from services.backend.translation import (
    ResilientTranslationRunner,
    TranslationContextStitcher,
)


@dataclass(slots=True)
class PipelineComponents:
    """Hold all pipeline runtime objects so they can be cleaned up."""
    capture: WASAPILoopbackCapture
    chunker: AudioFrameChunker
    asr_runner: ResilientAsrRunner
    aggregator: TranscriptSegmentAggregator
    translation_runner: ResilientTranslationRunner
    context_stitcher: TranslationContextStitcher
    format_adapter: AudioFormatAdapter | None = None


def _build_pipeline_components(
    *,
    session_id: str,
    config: AppConfig,
) -> PipelineComponents:
    """Construct all pipeline processing objects from current config."""
    capture = WASAPILoopbackCapture(
        session_id=session_id,
        sample_rate=config.audio.sample_rate,
        channels=config.audio.channels,
    )
    chunker = AudioFrameChunker(
        session_id=session_id,
        sample_rate=config.audio.sample_rate,
        channels=config.audio.channels,
        frame_duration_ms=1500,
    )
    asr_adapter = build_asr_adapter(
        config.asr_provider,
        source_language=config.languages.source_language,
        auto_detect_source=config.languages.auto_detect_source,
    )
    translation_adapter = build_translation_adapter(config.translation_provider)
    asr_runner = ResilientAsrRunner(asr_engine=asr_adapter)
    translation_runner = ResilientTranslationRunner(translation_engine=translation_adapter)
    aggregator = TranscriptSegmentAggregator(session_id=session_id)
    context_stitcher = TranslationContextStitcher(max_context_items=4)

    return PipelineComponents(
        capture=capture,
        chunker=chunker,
        asr_runner=asr_runner,
        aggregator=aggregator,
        translation_runner=translation_runner,
        context_stitcher=context_stitcher,
    )


class SessionPipeline:
    """Manages the background capture-transcribe-translate loop for one session."""

    def __init__(
        self,
        *,
        session_id: str,
        config: AppConfig,
        subtitle_buffer: SessionSubtitleBuffer,
        audio_status_tracker: AudioInputStatusTracker,
        session_journal: SessionRecordJournal,
        logger: logging.Logger,
    ) -> None:
        self._session_id = session_id
        self._config = config
        self._subtitle_buffer = subtitle_buffer
        self._audio_status_tracker = audio_status_tracker
        self._session_journal = session_journal
        self._logger = logger

        self._components: PipelineComponents | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()  # Set = paused
        self._started = False

    @property
    def is_running(self) -> bool:
        return self._started and not self._stop_event.is_set()

    @property
    def is_paused(self) -> bool:
        return self._pause_event.is_set()

    def start(self) -> None:
        """Build pipeline components, start capture, and launch processing thread."""
        if self._started:
            return

        self._components = _build_pipeline_components(
            session_id=self._session_id,
            config=self._config,
        )
        self._components.capture.start()

        # Create format adapter if device rate/channels differ from target
        capture = self._components.capture
        dev_rate = capture.device_sample_rate
        dev_ch = capture.device_channels
        tgt_rate = self._config.audio.sample_rate
        tgt_ch = self._config.audio.channels
        if dev_rate != tgt_rate or dev_ch != tgt_ch:
            self._components.format_adapter = AudioFormatAdapter(
                source_sample_rate=dev_rate,
                source_channels=dev_ch,
                target_sample_rate=tgt_rate,
                target_channels=tgt_ch,
            )
            self._logger.info(
                "pipeline_format_adapter",
                extra={
                    "event": "pipeline_format_adapter",
                    "session_id": self._session_id,
                    "device_rate": dev_rate,
                    "device_channels": dev_ch,
                    "target_rate": tgt_rate,
                    "target_channels": tgt_ch,
                },
            )

        self._audio_status_tracker.set_capturing(True)
        self._stop_event.clear()
        self._pause_event.clear()
        self._started = True

        self._thread = threading.Thread(
            target=self._run_loop,
            name=f"pipeline-{self._session_id[:8]}",
            daemon=True,
        )
        self._thread.start()
        self._logger.info(
            "pipeline_started",
            extra={"event": "pipeline_started", "session_id": self._session_id},
        )

    def pause(self) -> None:
        """Pause processing (capture continues but frames are discarded)."""
        self._pause_event.set()
        self._audio_status_tracker.set_capturing(False)
        self._logger.info(
            "pipeline_paused",
            extra={"event": "pipeline_paused", "session_id": self._session_id},
        )

    def resume(self) -> None:
        """Resume processing after pause."""
        self._pause_event.clear()
        self._audio_status_tracker.set_capturing(True)
        self._logger.info(
            "pipeline_resumed",
            extra={"event": "pipeline_resumed", "session_id": self._session_id},
        )

    def stop(self, timeout_seconds: float = 5.0) -> None:
        """Signal stop, join thread, release capture resources."""
        if not self._started:
            return

        self._stop_event.set()
        self._pause_event.clear()  # Unblock if paused

        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=timeout_seconds)
            if self._thread.is_alive():
                self._logger.warning(
                    "pipeline_thread_join_timeout",
                    extra={
                        "event": "pipeline_thread_join_timeout",
                        "session_id": self._session_id,
                        "timeout_seconds": timeout_seconds,
                    },
                )

        # Flush remaining partials
        if self._components is not None:
            try:
                flushed = self._components.aggregator.flush()
                self._process_finalized_segments(flushed)
            except Exception as exc:
                self._logger.warning(
                    "pipeline_flush_error",
                    extra={
                        "event": "pipeline_flush_error",
                        "session_id": self._session_id,
                        "error": str(exc),
                    },
                )

            # Release capture
            try:
                self._components.capture.stop()
            except Exception:
                pass

        self._audio_status_tracker.set_capturing(False)
        self._started = False
        self._thread = None
        self._components = None

        self._logger.info(
            "pipeline_stopped",
            extra={"event": "pipeline_stopped", "session_id": self._session_id},
        )

    # ── internal loop ──────────────────────────────────────────

    def _run_loop(self) -> None:
        """Main processing loop running in background thread."""
        assert self._components is not None
        comp = self._components
        finalized_ids: set[str] = set()

        while not self._stop_event.is_set():
            # If paused, still read frames to avoid buffer overflow but discard them.
            if self._pause_event.is_set():
                try:
                    comp.capture.read_frame()
                except Exception:
                    pass
                time.sleep(0.05)
                continue

            try:
                frame = comp.capture.read_frame()
            except Exception as exc:
                self._logger.warning(
                    "pipeline_capture_error",
                    extra={
                        "event": "pipeline_capture_error",
                        "session_id": self._session_id,
                        "error": str(exc),
                    },
                )
                time.sleep(0.1)
                continue

            if frame is None:
                time.sleep(0.01)
                continue

            # Update audio activity level
            self._audio_status_tracker.ingest_pcm(frame.pcm_bytes)

            # Adapt sample rate/channels if device differs from config target
            if comp.format_adapter is not None:
                adapted_pcm = comp.format_adapter.adapt_pcm(frame.pcm_bytes)
            else:
                adapted_pcm = frame.pcm_bytes

            # Chunk into fixed-size frames (using target config rate)
            chunks = comp.chunker.ingest(
                adapted_pcm,
                capture_timestamp_ms=frame.timestamp_ms,
            )
            for chunk in chunks:
                if self._stop_event.is_set():
                    break
                self._process_chunk(chunk, finalized_ids)

    def _process_chunk(self, chunk, finalized_ids: set[str]) -> None:
        """Run one chunk through ASR → aggregation → translation → buffer."""
        assert self._components is not None
        comp = self._components

        # ASR
        try:
            asr_outcome = comp.asr_runner.transcribe(chunk)
        except Exception as exc:
            self._logger.warning(
                "pipeline_asr_error",
                extra={
                    "event": "pipeline_asr_error",
                    "session_id": self._session_id,
                    "error": str(exc),
                },
            )
            return

        if asr_outcome.degraded and asr_outcome.user_error is not None:
            self._logger.warning(
                "pipeline_asr_degraded",
                extra={
                    "event": "pipeline_asr_degraded",
                    "session_id": self._session_id,
                    "error_code": asr_outcome.user_error.code.value,
                    "message": asr_outcome.user_error.user_message,
                },
            )

        if not asr_outcome.segments:
            return

        # Aggregation
        try:
            agg_result = comp.aggregator.ingest(asr_outcome.segments)
        except Exception as exc:
            self._logger.warning(
                "pipeline_aggregation_error",
                extra={
                    "event": "pipeline_aggregation_error",
                    "session_id": self._session_id,
                    "error": str(exc),
                },
            )
            return

        # Process finalized segments through translation
        segments_to_translate = [
            seg for seg in agg_result.finalized_segments
            if seg.segment_id not in finalized_ids
        ]
        self._process_finalized_segments(segments_to_translate)
        for seg in segments_to_translate:
            finalized_ids.add(seg.segment_id)

    def _process_finalized_segments(self, segments) -> None:
        """Translate finalized segments and push to subtitle buffer."""
        if not segments:
            return
        assert self._components is not None
        comp = self._components
        config = self._config

        for segment in segments:
            source_text = segment.text.strip()
            if not source_text:
                continue

            # Build translation request with context
            preparation = comp.context_stitcher.prepare(segment)
            request = TranslationRequest(
                session_id=segment.session_id,
                segment_id=segment.segment_id,
                source_text=preparation.source_text,
                source_language=segment.source_language,
                target_language=config.languages.target_language,
                context_window=preparation.context_window,
            )

            translated_text = source_text  # fallback
            try:
                tr_outcome = comp.translation_runner.translate(request)
                translated_text = tr_outcome.result.translated_text
                if tr_outcome.degraded:
                    self._logger.warning(
                        "pipeline_translation_degraded",
                        extra={
                            "event": "pipeline_translation_degraded",
                            "session_id": self._session_id,
                            "segment_id": segment.segment_id,
                        },
                    )
            except Exception as exc:
                self._logger.warning(
                    "pipeline_translation_error",
                    extra={
                        "event": "pipeline_translation_error",
                        "session_id": self._session_id,
                        "segment_id": segment.segment_id,
                        "error": str(exc),
                    },
                )

            # Push to subtitle buffer (UI polls this)
            entry = self._subtitle_buffer.append(
                source_text=source_text,
                translated_text=translated_text,
                status=EntryStatus.TRANSLATED,
            )

            # Write to journal for persistence
            try:
                self._session_journal.append_entry(entry)
            except Exception as exc:
                self._logger.warning(
                    "pipeline_journal_error",
                    extra={
                        "event": "pipeline_journal_error",
                        "session_id": self._session_id,
                        "error": str(exc),
                    },
                )


from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.contracts import ErrorCode, SegmentState, TranslationRequest
from services.backend.adapters import build_asr_adapter, build_translation_adapter
from services.backend.audio import AudioFrameChunker, WASAPILoopbackCapture
from services.backend.config import ConfigManager
from services.backend.config.schema import ProviderKind
from services.backend.transcription import ResilientAsrRunner
from services.backend.translation import ResilientTranslationRunner


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Real-chain probe: capture system audio -> ASR -> translation."
    )
    parser.add_argument(
        "--config-path",
        type=Path,
        default=Path("runtime") / "config" / "app_config.json",
    )
    parser.add_argument("--duration-seconds", type=int, default=120)
    parser.add_argument("--chunk-duration-ms", type=int, default=1500)
    parser.add_argument("--max-context-items", type=int, default=4)
    parser.add_argument(
        "--output-file",
        type=Path,
        default=Path("runtime") / "exports" / "real_chain" / "real_chain_probe_latest.txt",
    )
    return parser.parse_args()


def _ensure_ready_for_real_chain(config_path: Path):
    manager = ConfigManager(config_path)
    config = manager.load()

    if config.asr_provider.kind != ProviderKind.OPENAI_COMPATIBLE:
        raise RuntimeError(
            "Real chain probe requires `asr_provider.kind=openai_compatible` for real ASR. "
            "Current provider is not real ASR capable."
        )
    if not config.asr_provider.api_key:
        raise RuntimeError(
            "Real chain probe requires ASR API key. "
            "Please set API key in runtime/config/app_config.json or /api/settings/basic."
        )
    if config.translation_provider.kind == ProviderKind.OPENAI_COMPATIBLE and not config.translation_provider.api_key:
        raise RuntimeError(
            "Translation provider is API mode but API key is missing. "
            "Please set translation API key."
        )
    return config


def _resolve_output_path(raw: Path) -> Path:
    if raw.is_absolute():
        target = raw
    else:
        target = (PROJECT_ROOT / raw).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _format_line(payload: dict[str, object]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def run() -> int:
    args = _parse_args()
    if args.duration_seconds <= 0:
        raise ValueError("duration_seconds must be > 0")
    if args.chunk_duration_ms <= 0:
        raise ValueError("chunk_duration_ms must be > 0")
    if args.max_context_items < 0:
        raise ValueError("max_context_items must be >= 0")

    config = _ensure_ready_for_real_chain(args.config_path)
    output_path = _resolve_output_path(args.output_file)

    session_id = f"real-chain-{uuid4().hex[:8]}"
    capture = WASAPILoopbackCapture(
        session_id=session_id,
        sample_rate=config.audio.sample_rate,
        channels=config.audio.channels,
    )
    chunker = AudioFrameChunker(
        session_id=session_id,
        sample_rate=config.audio.sample_rate,
        channels=config.audio.channels,
        frame_duration_ms=args.chunk_duration_ms,
    )
    asr_adapter = build_asr_adapter(
        config.asr_provider,
        source_language=config.languages.source_language,
        auto_detect_source=config.languages.auto_detect_source,
    )
    translation_adapter = build_translation_adapter(config.translation_provider)
    asr_runner = ResilientAsrRunner(asr_engine=asr_adapter)
    translation_runner = ResilientTranslationRunner(translation_engine=translation_adapter)

    running = True

    def _handle_sigint(_signum, _frame):  # noqa: ANN001
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _handle_sigint)

    final_segment_ids: set[str] = set()
    context_window: list[str] = []
    transcript_count = 0
    translated_count = 0
    degraded_count = 0
    lines: list[str] = []

    print(f"[real-chain] session_id={session_id}")
    print(f"[real-chain] config_path={args.config_path}")
    print("[real-chain] Start now, then play a video with audible system sound.")

    started_at = time.monotonic()
    capture.start()
    try:
        while running and (time.monotonic() - started_at) < args.duration_seconds:
            frame = capture.read_frame()
            if frame is None:
                continue
            frames = chunker.ingest(frame.pcm_bytes, capture_timestamp_ms=frame.timestamp_ms)
            for chunk_frame in frames:
                asr_outcome = asr_runner.transcribe(chunk_frame)
                if asr_outcome.user_error is not None:
                    print(
                        f"[asr-warning] code={asr_outcome.user_error.code.value} "
                        f"message={asr_outcome.user_error.user_message}"
                    )
                for segment in asr_outcome.segments:
                    if segment.state != SegmentState.FINAL:
                        continue
                    if segment.segment_id in final_segment_ids:
                        continue
                    final_segment_ids.add(segment.segment_id)
                    transcript_count += 1

                    req = TranslationRequest(
                        session_id=segment.session_id,
                        segment_id=segment.segment_id,
                        source_text=segment.text,
                        source_language=segment.source_language,
                        target_language=config.languages.target_language,
                        context_window=context_window[-args.max_context_items :],
                    )
                    tr_outcome = translation_runner.translate(req)
                    if tr_outcome.degraded:
                        degraded_count += 1
                    translated_count += 1
                    context_window.append(segment.text)
                    record = {
                        "at_ms": time.time_ns() // 1_000_000,
                        "segment_id": segment.segment_id,
                        "source_language": segment.source_language,
                        "source_text": segment.text,
                        "translated_text": tr_outcome.result.translated_text,
                        "degraded": tr_outcome.degraded,
                        "error_code": (
                            tr_outcome.user_error.code.value if tr_outcome.user_error is not None else None
                        ),
                    }
                    lines.append(_format_line(record))
                    print(
                        f"[segment] #{transcript_count} "
                        f"src={segment.text} | dst={tr_outcome.result.translated_text}"
                    )
    finally:
        capture.stop()

    summary = {
        "session_id": session_id,
        "duration_seconds": args.duration_seconds,
        "chunk_duration_ms": args.chunk_duration_ms,
        "transcript_count": transcript_count,
        "translated_count": translated_count,
        "degraded_count": degraded_count,
        "output_file": str(output_path),
    }
    output_body = "\n".join(lines + [_format_line({"summary": summary})]) + "\n"
    output_path.write_text(output_body, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))

    if transcript_count == 0:
        print(
            "[real-chain] No final transcript captured. "
            "Check system audio playback, capture permission, and ASR provider availability."
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(run())

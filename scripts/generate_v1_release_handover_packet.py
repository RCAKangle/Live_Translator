from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _load_json(path: Path) -> dict[str, object]:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"json file not found: {resolved}")
    return json.loads(resolved.read_text(encoding="utf-8-sig"))


def _normalize_maybe_path(path_text: str) -> Path | None:
    if not path_text or path_text == "(not found)":
        return None
    raw = Path(path_text)
    if raw.is_absolute():
        return raw
    return (PROJECT_ROOT / raw).resolve()


def evaluate_handover_packet(
    *,
    stable_record_summary: dict[str, object],
    release_integrity_summary: dict[str, object],
    release_index_summary: dict[str, object],
    release_notes_summary: dict[str, object],
) -> dict[str, object]:
    record_status = str(stable_record_summary.get("record_status", "blocked"))
    manifest_status = str(release_integrity_summary.get("manifest_status", "blocked"))
    index_status = str(release_index_summary.get("index_status", "blocked"))
    release_ready = bool(stable_record_summary.get("release_ready", False))
    stable_release_path_text = str(stable_record_summary.get("stable_release_path", "")).strip()
    rollback_candidate_paths = release_index_summary.get("rollback_candidate_paths", [])
    if not isinstance(rollback_candidate_paths, list):
        rollback_candidate_paths = []

    release_notes_manifest_found = bool(release_notes_summary.get("release_manifest_found", False))
    release_notes_markdown = _normalize_maybe_path(str(release_notes_summary.get("markdown_path", "")))
    package_notes_path = _normalize_maybe_path(str(release_notes_summary.get("package_notes_path", "")))

    release_notes_ready = bool(
        release_notes_manifest_found
        and release_notes_markdown is not None
        and release_notes_markdown.exists()
        and package_notes_path is not None
        and package_notes_path.exists()
    )

    blockers: list[str] = []
    if record_status != "pass":
        blockers.append(f"record_status is `{record_status}`")
    if manifest_status != "pass":
        blockers.append(f"manifest_status is `{manifest_status}`")
    if index_status != "pass":
        blockers.append(f"index_status is `{index_status}`")
    if not release_ready:
        blockers.append("release_ready is false")
    if not stable_release_path_text:
        blockers.append("stable_release_path is empty")
    if not release_notes_ready:
        blockers.append("release notes are not ready in package and artifacts")

    stable_release_path = _normalize_maybe_path(stable_release_path_text)
    launch_command = ""
    if stable_release_path is not None:
        launch_command = f'powershell -ExecutionPolicy Bypass -File "{stable_release_path / "Start-LiveTranslator.ps1"}" -NoBrowser'

    rollback_command = ""
    rollback_target = ""
    if rollback_candidate_paths:
        rollback_target = str(rollback_candidate_paths[0])
        rollback_path = _normalize_maybe_path(rollback_target)
        if rollback_path is not None:
            rollback_command = f'powershell -ExecutionPolicy Bypass -File "{rollback_path / "Start-LiveTranslator.ps1"}" -NoBrowser'

    handover_status = "pass" if not blockers else "blocked"
    return {
        "handover_status": handover_status,
        "ready_for_distribution": handover_status == "pass",
        "record_status": record_status,
        "manifest_status": manifest_status,
        "index_status": index_status,
        "release_ready": release_ready,
        "release_notes_ready": release_notes_ready,
        "stable_release_path": stable_release_path_text,
        "rollback_candidate_count": len(rollback_candidate_paths),
        "rollback_primary_path": rollback_target,
        "launch_command": launch_command,
        "rollback_command": rollback_command,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_release_handover_packet_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    stable_record_summary_path: Path,
    release_integrity_summary_path: Path,
    release_index_summary_path: Path,
    release_notes_summary_path: Path,
    handover_result: dict[str, object],
) -> str:
    blockers = handover_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Release Handover Packet

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Stable Record Summary: `{stable_record_summary_path}`
- Release Integrity Summary: `{release_integrity_summary_path}`
- Release Index Summary: `{release_index_summary_path}`
- Release Notes Summary: `{release_notes_summary_path}`

## Handover Result
- handover_status: `{handover_result.get("handover_status", "blocked")}`
- ready_for_distribution: `{handover_result.get("ready_for_distribution", False)}`
- record_status: `{handover_result.get("record_status", "blocked")}`
- manifest_status: `{handover_result.get("manifest_status", "blocked")}`
- index_status: `{handover_result.get("index_status", "blocked")}`
- release_ready: `{handover_result.get("release_ready", False)}`
- release_notes_ready: `{handover_result.get("release_notes_ready", False)}`
- stable_release_path: `{handover_result.get("stable_release_path", "")}`
- rollback_candidate_count: `{handover_result.get("rollback_candidate_count", 0)}`
- rollback_primary_path: `{handover_result.get("rollback_primary_path", "")}`
- blocker_count: `{handover_result.get("blocker_count", 0)}`

## Operations
- launch_command: `{handover_result.get("launch_command", "")}`
- rollback_command: `{handover_result.get("rollback_command", "")}`

## Blockers
{blocker_lines}
"""


def generate_v1_release_handover_packet(
    *,
    version_label: str,
    stable_record_summary_json: Path,
    release_integrity_summary_json: Path,
    release_index_summary_json: Path,
    release_notes_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    stable_record_summary_path = _resolve_path(stable_record_summary_json)
    release_integrity_summary_path = _resolve_path(release_integrity_summary_json)
    release_index_summary_path = _resolve_path(release_index_summary_json)
    release_notes_summary_path = _resolve_path(release_notes_summary_json)

    stable_record_summary = _load_json(stable_record_summary_json)
    release_integrity_summary = _load_json(release_integrity_summary_json)
    release_index_summary = _load_json(release_index_summary_json)
    release_notes_summary = _load_json(release_notes_summary_json)

    handover_result = evaluate_handover_packet(
        stable_record_summary=stable_record_summary,
        release_integrity_summary=release_integrity_summary,
        release_index_summary=release_index_summary,
        release_notes_summary=release_notes_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_release_handover_packet_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        stable_record_summary_path=stable_record_summary_path,
        release_integrity_summary_path=release_integrity_summary_path,
        release_index_summary_path=release_index_summary_path,
        release_notes_summary_path=release_notes_summary_path,
        handover_result=handover_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "stable_record_summary_path": str(stable_record_summary_path),
        "release_integrity_summary_path": str(release_integrity_summary_path),
        "release_index_summary_path": str(release_index_summary_path),
        "release_notes_summary_path": str(release_notes_summary_path),
        **handover_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 release handover packet.")
    parser.add_argument("--version-label", default="v1", help="Release handover packet version label.")
    parser.add_argument(
        "--stable-record-summary-json",
        default="dev_artifacts/releases/release_index/V1_stable_release_record_stage10_step4_part2.summary.json",
        help="Stable release record summary json path.",
    )
    parser.add_argument(
        "--release-integrity-summary-json",
        default="dev_artifacts/releases/release_index/V1_release_integrity_manifest_stage10_step4_part3.summary.json",
        help="Release integrity manifest summary json path.",
    )
    parser.add_argument(
        "--release-index-summary-json",
        default="dev_artifacts/releases/release_index/V1_release_rollback_index_stage10_step4_part1.summary.json",
        help="Release rollback index summary json path.",
    )
    parser.add_argument(
        "--release-notes-summary-json",
        default="dev_artifacts/releases/release_notes/ReleaseNotes_stage10_step4_part4.summary.json",
        help="Release notes summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/releases/release_index/V1_release_handover_packet_latest.md",
        help="Output markdown path.",
    )
    parser.add_argument(
        "--summary-json-file",
        default="",
        help="Optional summary json output path. Defaults to output markdown with .json suffix.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    target = generate_v1_release_handover_packet(
        version_label=args.version_label.strip() or "v1",
        stable_record_summary_json=Path(args.stable_record_summary_json),
        release_integrity_summary_json=Path(args.release_integrity_summary_json),
        release_index_summary_json=Path(args.release_index_summary_json),
        release_notes_summary_json=Path(args.release_notes_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

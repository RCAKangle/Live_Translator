from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    "LiveTranslator.exe",
    "Start-LiveTranslator.ps1",
    "Start-LiveTranslator.cmd",
    "release_manifest.json",
)


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _load_json(path: Path) -> dict[str, object]:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"json file not found: {resolved}")
    return json.loads(resolved.read_text(encoding="utf-8-sig"))


def evaluate_stable_release_record(
    *,
    signoff_summary: dict[str, object],
    release_index_summary: dict[str, object],
) -> dict[str, object]:
    signoff_status = str(signoff_summary.get("signoff_status", "blocked"))
    release_ready = bool(signoff_summary.get("release_ready", False))
    index_status = str(release_index_summary.get("index_status", "blocked"))
    stable_release_path_value = str(release_index_summary.get("stable_release_path", "")).strip()
    rollback_candidate_count = int(release_index_summary.get("rollback_candidate_count", 0))

    file_checks: list[dict[str, object]] = []
    blockers: list[str] = []
    stable_release_path = Path(stable_release_path_value) if stable_release_path_value else None

    if signoff_status != "pass":
        blockers.append(f"signoff_status is `{signoff_status}`")
    if not release_ready:
        blockers.append("release_ready is false")
    if index_status != "pass":
        blockers.append(f"index_status is `{index_status}`")
    if stable_release_path is None:
        blockers.append("stable_release_path is empty")
    else:
        if not stable_release_path.exists():
            blockers.append(f"stable_release_path missing: {stable_release_path}")
        for rel in REQUIRED_FILES:
            target = stable_release_path / rel
            exists = target.exists()
            file_checks.append(
                {
                    "required_file": rel,
                    "path": str(target),
                    "exists": exists,
                }
            )
            if not exists:
                blockers.append(f"required file missing: {rel}")

    record_status = "pass" if not blockers else "blocked"
    return {
        "record_status": record_status,
        "release_ready": release_ready,
        "signoff_status": signoff_status,
        "index_status": index_status,
        "stable_release_path": stable_release_path_value,
        "rollback_candidate_count": rollback_candidate_count,
        "required_file_check_count": len(file_checks),
        "required_file_missing_count": sum(1 for item in file_checks if not bool(item.get("exists", False))),
        "required_file_checks": file_checks,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_stable_release_record_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    signoff_summary_path: Path,
    release_index_summary_path: Path,
    record: dict[str, object],
) -> str:
    file_checks = record.get("required_file_checks", [])
    if isinstance(file_checks, list) and file_checks:
        file_rows = "\n".join(
            f"| `{item.get('required_file', '')}` | `{item.get('path', '')}` | `{item.get('exists', False)}` |"
            for item in file_checks
            if isinstance(item, dict)
        )
    else:
        file_rows = "| - | - | - |"

    blockers = record.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Stable Release Record

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Signoff Summary: `{signoff_summary_path}`
- Release Index Summary: `{release_index_summary_path}`

## Record Result
- record_status: `{record.get("record_status", "blocked")}`
- signoff_status: `{record.get("signoff_status", "blocked")}`
- release_ready: `{record.get("release_ready", False)}`
- index_status: `{record.get("index_status", "blocked")}`
- stable_release_path: `{record.get("stable_release_path", "")}`
- rollback_candidate_count: `{record.get("rollback_candidate_count", 0)}`
- required_file_check_count: `{record.get("required_file_check_count", 0)}`
- required_file_missing_count: `{record.get("required_file_missing_count", 0)}`
- blocker_count: `{record.get("blocker_count", 0)}`

## Required File Checks
| Required File | Path | Exists |
| --- | --- | --- |
{file_rows}

## Blockers
{blocker_lines}
"""


def generate_v1_stable_release_record(
    *,
    version_label: str,
    signoff_summary_json: Path,
    release_index_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    signoff_summary_path = _resolve_path(signoff_summary_json)
    release_index_summary_path = _resolve_path(release_index_summary_json)
    signoff_summary = _load_json(signoff_summary_json)
    release_index_summary = _load_json(release_index_summary_json)

    record = evaluate_stable_release_record(
        signoff_summary=signoff_summary,
        release_index_summary=release_index_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_stable_release_record_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        signoff_summary_path=signoff_summary_path,
        release_index_summary_path=release_index_summary_path,
        record=record,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "signoff_summary_path": str(signoff_summary_path),
        "release_index_summary_path": str(release_index_summary_path),
        **record,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 stable release record.")
    parser.add_argument("--version-label", default="v1", help="Stable release record version label.")
    parser.add_argument(
        "--signoff-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_signoff_decision_stage10_step3_part3.summary.json",
        help="Signoff summary json path.",
    )
    parser.add_argument(
        "--release-index-summary-json",
        default="dev_artifacts/releases/release_index/V1_release_rollback_index_stage10_step4_part1.summary.json",
        help="Release rollback index summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/releases/release_index/V1_stable_release_record_latest.md",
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
    target = generate_v1_stable_release_record(
        version_label=args.version_label.strip() or "v1",
        signoff_summary_json=Path(args.signoff_summary_json),
        release_index_summary_json=Path(args.release_index_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import hashlib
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


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_release_file_hashes(release_path: Path, release_type: str) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for rel in REQUIRED_FILES:
        target = release_path / rel
        if not target.exists():
            continue
        items.append(
            {
                "release_type": release_type,
                "release_path": str(release_path),
                "file": rel,
                "path": str(target),
                "size_bytes": int(target.stat().st_size),
                "sha256": _sha256_file(target),
            }
        )
    return items


def evaluate_integrity_manifest(
    *,
    stable_record_summary: dict[str, object],
    release_index_summary: dict[str, object],
    entries: list[dict[str, object]],
) -> dict[str, object]:
    record_status = str(stable_record_summary.get("record_status", "blocked"))
    signoff_status = str(stable_record_summary.get("signoff_status", "blocked"))
    index_status = str(stable_record_summary.get("index_status", "blocked"))
    required_file_missing_count = int(stable_record_summary.get("required_file_missing_count", 999))
    stable_release_path = str(stable_record_summary.get("stable_release_path", "")).strip()
    rollback_candidate_count = int(release_index_summary.get("rollback_candidate_count", 0))

    stable_count = sum(1 for item in entries if str(item.get("release_type", "")) == "stable")
    rollback_count = sum(1 for item in entries if str(item.get("release_type", "")) == "rollback")

    blockers: list[str] = []
    if record_status != "pass":
        blockers.append(f"record_status is `{record_status}`")
    if signoff_status != "pass":
        blockers.append(f"signoff_status is `{signoff_status}`")
    if index_status != "pass":
        blockers.append(f"index_status is `{index_status}`")
    if required_file_missing_count > 0:
        blockers.append(f"required_file_missing_count is {required_file_missing_count}")
    if not stable_release_path:
        blockers.append("stable_release_path is empty")
    if stable_count < len(REQUIRED_FILES):
        blockers.append(f"stable hashed file count is {stable_count}, expected at least {len(REQUIRED_FILES)}")
    if rollback_candidate_count > 0 and rollback_count == 0:
        blockers.append("rollback candidates exist but no rollback file hashes collected")

    manifest_status = "pass" if not blockers else "blocked"
    return {
        "manifest_status": manifest_status,
        "record_status": record_status,
        "signoff_status": signoff_status,
        "index_status": index_status,
        "stable_release_path": stable_release_path,
        "rollback_candidate_count": rollback_candidate_count,
        "stable_file_hash_count": stable_count,
        "rollback_file_hash_count": rollback_count,
        "total_file_hash_count": len(entries),
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_release_integrity_manifest_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    stable_record_summary_path: Path,
    release_index_summary_path: Path,
    manifest_result: dict[str, object],
    entries: list[dict[str, object]],
) -> str:
    if entries:
        rows = "\n".join(
            f"| {item['release_type']} | `{item['file']}` | `{item['size_bytes']}` | `{item['sha256']}` | `{item['path']}` |"
            for item in entries
        )
    else:
        rows = "| - | - | - | - | - |"

    blockers = manifest_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Release Integrity Manifest

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Stable Record Summary: `{stable_record_summary_path}`
- Release Index Summary: `{release_index_summary_path}`

## Manifest Result
- manifest_status: `{manifest_result.get("manifest_status", "blocked")}`
- record_status: `{manifest_result.get("record_status", "blocked")}`
- signoff_status: `{manifest_result.get("signoff_status", "blocked")}`
- index_status: `{manifest_result.get("index_status", "blocked")}`
- stable_release_path: `{manifest_result.get("stable_release_path", "")}`
- rollback_candidate_count: `{manifest_result.get("rollback_candidate_count", 0)}`
- stable_file_hash_count: `{manifest_result.get("stable_file_hash_count", 0)}`
- rollback_file_hash_count: `{manifest_result.get("rollback_file_hash_count", 0)}`
- total_file_hash_count: `{manifest_result.get("total_file_hash_count", 0)}`
- blocker_count: `{manifest_result.get("blocker_count", 0)}`

## File Hash Table
| Release Type | File | Size Bytes | SHA256 | Path |
| --- | --- | ---: | --- | --- |
{rows}

## Blockers
{blocker_lines}
"""


def generate_v1_release_integrity_manifest(
    *,
    version_label: str,
    stable_record_summary_json: Path,
    release_index_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    stable_record_summary_path = _resolve_path(stable_record_summary_json)
    release_index_summary_path = _resolve_path(release_index_summary_json)
    stable_record_summary = _load_json(stable_record_summary_json)
    release_index_summary = _load_json(release_index_summary_json)

    stable_release_path_text = str(stable_record_summary.get("stable_release_path", "")).strip()
    stable_release_path = Path(stable_release_path_text) if stable_release_path_text else None
    entries: list[dict[str, object]] = []
    if stable_release_path is not None and stable_release_path.exists():
        entries.extend(_collect_release_file_hashes(stable_release_path, "stable"))

    rollback_paths = release_index_summary.get("rollback_candidate_paths", [])
    if isinstance(rollback_paths, list):
        for path_text in rollback_paths:
            if not isinstance(path_text, str):
                continue
            release_path = Path(path_text)
            if not release_path.exists():
                continue
            entries.extend(_collect_release_file_hashes(release_path, "rollback"))

    manifest_result = evaluate_integrity_manifest(
        stable_record_summary=stable_record_summary,
        release_index_summary=release_index_summary,
        entries=entries,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_release_integrity_manifest_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        stable_record_summary_path=stable_record_summary_path,
        release_index_summary_path=release_index_summary_path,
        manifest_result=manifest_result,
        entries=entries,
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
        "release_index_summary_path": str(release_index_summary_path),
        **manifest_result,
        "entries": entries,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 release integrity manifest.")
    parser.add_argument("--version-label", default="v1", help="Release integrity manifest version label.")
    parser.add_argument(
        "--stable-record-summary-json",
        default="dev_artifacts/releases/release_index/V1_stable_release_record_stage10_step4_part2.summary.json",
        help="Stable release record summary json path.",
    )
    parser.add_argument(
        "--release-index-summary-json",
        default="dev_artifacts/releases/release_index/V1_release_rollback_index_stage10_step4_part1.summary.json",
        help="Release rollback index summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/releases/release_index/V1_release_integrity_manifest_latest.md",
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
    target = generate_v1_release_integrity_manifest(
        version_label=args.version_label.strip() or "v1",
        stable_record_summary_json=Path(args.stable_record_summary_json),
        release_index_summary_json=Path(args.release_index_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

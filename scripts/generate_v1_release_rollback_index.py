from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RELEASE_PREFIX = "LiveTranslator_windows_x64_v"


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _load_json(path: Path) -> dict[str, object]:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"json file not found: {resolved}")
    return json.loads(resolved.read_text(encoding="utf-8-sig"))


def discover_release_dirs(releases_root: Path) -> list[Path]:
    root = _resolve_path(releases_root)
    if not root.exists():
        return []
    candidates = [
        item
        for item in root.iterdir()
        if item.is_dir() and item.name.startswith(RELEASE_PREFIX)
    ]
    candidates.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates


def evaluate_release_index(
    *,
    signoff_summary: dict[str, object],
    release_dirs: list[Path],
    rollback_candidate_limit: int,
) -> dict[str, object]:
    signoff_status = str(signoff_summary.get("signoff_status", "blocked"))
    release_ready = bool(signoff_summary.get("release_ready", False))
    release_count = len(release_dirs)
    stable_release = release_dirs[0] if release_dirs else None
    rollback_candidates = release_dirs[1 : 1 + max(0, rollback_candidate_limit)] if release_count > 1 else []

    blockers: list[str] = []
    if signoff_status != "pass":
        blockers.append(f"signoff_status is `{signoff_status}`")
    if not release_ready:
        blockers.append("release_ready is false")
    if release_count == 0:
        blockers.append("no release package found under releases root")

    index_status = "pass" if not blockers else "blocked"
    return {
        "index_status": index_status,
        "signoff_status": signoff_status,
        "release_ready": release_ready,
        "release_count": release_count,
        "stable_release_path": str(stable_release) if stable_release is not None else "",
        "rollback_candidate_count": len(rollback_candidates),
        "rollback_candidate_paths": [str(item) for item in rollback_candidates],
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_release_rollback_index_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    signoff_summary_path: Path,
    releases_root: Path,
    index_result: dict[str, object],
) -> str:
    rollback_paths = index_result.get("rollback_candidate_paths", [])
    if isinstance(rollback_paths, list) and rollback_paths:
        rollback_rows = "\n".join(f"| {i + 1} | `{path}` |" for i, path in enumerate(rollback_paths))
    else:
        rollback_rows = "| - | - |"

    blockers = index_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Release Rollback Index

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Signoff Summary: `{signoff_summary_path}`
- Releases Root: `{releases_root}`

## Release Decision
- index_status: `{index_result.get("index_status", "blocked")}`
- signoff_status: `{index_result.get("signoff_status", "blocked")}`
- release_ready: `{index_result.get("release_ready", False)}`
- release_count: `{index_result.get("release_count", 0)}`
- stable_release_path: `{index_result.get("stable_release_path", "")}`
- rollback_candidate_count: `{index_result.get("rollback_candidate_count", 0)}`
- blocker_count: `{index_result.get("blocker_count", 0)}`

## Rollback Candidates
| Priority | Release Path |
| --- | --- |
{rollback_rows}

## Blockers
{blocker_lines}
"""


def generate_v1_release_rollback_index(
    *,
    version_label: str,
    signoff_summary_json: Path,
    releases_root: Path,
    rollback_candidate_limit: int,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    signoff_summary_path = _resolve_path(signoff_summary_json)
    resolved_releases_root = _resolve_path(releases_root)
    signoff_summary = _load_json(signoff_summary_json)
    release_dirs = discover_release_dirs(releases_root)
    index_result = evaluate_release_index(
        signoff_summary=signoff_summary,
        release_dirs=release_dirs,
        rollback_candidate_limit=rollback_candidate_limit,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_release_rollback_index_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        signoff_summary_path=signoff_summary_path,
        releases_root=resolved_releases_root,
        index_result=index_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "signoff_summary_path": str(signoff_summary_path),
        "releases_root": str(resolved_releases_root),
        **index_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 release rollback index.")
    parser.add_argument("--version-label", default="v1", help="Release index version label.")
    parser.add_argument(
        "--signoff-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_signoff_decision_stage10_step3_part3.summary.json",
        help="Acceptance signoff summary json path.",
    )
    parser.add_argument(
        "--releases-root",
        default="dev_artifacts/releases",
        help="Releases root directory.",
    )
    parser.add_argument(
        "--rollback-candidate-limit",
        type=int,
        default=5,
        help="Maximum rollback candidate count.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/releases/release_index/V1_release_rollback_index_latest.md",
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
    target = generate_v1_release_rollback_index(
        version_label=args.version_label.strip() or "v1",
        signoff_summary_json=Path(args.signoff_summary_json),
        releases_root=Path(args.releases_root),
        rollback_candidate_limit=max(0, int(args.rollback_candidate_limit)),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

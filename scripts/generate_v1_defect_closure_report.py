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
    return json.loads(resolved.read_text(encoding="utf-8"))


def evaluate_defect_closure(triage_summary: dict[str, object]) -> dict[str, object]:
    triage_status = str(triage_summary.get("triage_status", "blocked"))
    issue_total_count = int(triage_summary.get("issue_total_count", 0))
    issue_open_count = int(triage_summary.get("issue_open_count", 0))
    blocker_open_count = int(triage_summary.get("blocker_open_count", 0))
    resolved_issue_count = max(0, issue_total_count - issue_open_count)

    closure_blockers: list[str] = []
    if triage_status != "pass":
        closure_blockers.append(f"triage_status is `{triage_status}`")
    if blocker_open_count > 0:
        closure_blockers.append(f"blocker_open_count is {blocker_open_count}")
    if issue_open_count > 0:
        closure_blockers.append(f"issue_open_count is {issue_open_count}")

    closure_status = "pass" if not closure_blockers else "blocked"
    return {
        "closure_status": closure_status,
        "triage_status": triage_status,
        "issue_total_count": issue_total_count,
        "issue_open_count": issue_open_count,
        "resolved_issue_count": resolved_issue_count,
        "blocker_open_count": blocker_open_count,
        "closure_blockers": closure_blockers,
    }


def build_closure_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    triage_summary_path: Path,
    closure_result: dict[str, object],
) -> str:
    blockers = closure_result.get("closure_blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Defect Closure Report

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Triage Summary: `{triage_summary_path}`

## Closure Result
- closure_status: `{closure_result.get("closure_status", "blocked")}`
- triage_status: `{closure_result.get("triage_status", "blocked")}`
- issue_total_count: `{closure_result.get("issue_total_count", 0)}`
- issue_open_count: `{closure_result.get("issue_open_count", 0)}`
- resolved_issue_count: `{closure_result.get("resolved_issue_count", 0)}`
- blocker_open_count: `{closure_result.get("blocker_open_count", 0)}`

## Closure Blockers
{blocker_lines}
"""


def generate_defect_closure_report(
    *,
    version_label: str,
    triage_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    triage_summary_path = _resolve_path(triage_summary_json)
    triage_summary = _load_json(triage_summary_json)
    closure_result = evaluate_defect_closure(triage_summary)
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_closure_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        triage_summary_path=triage_summary_path,
        closure_result=closure_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "triage_summary_path": str(triage_summary_path),
        **closure_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 defect closure report.")
    parser.add_argument("--version-label", default="v1", help="Defect closure report version label.")
    parser.add_argument(
        "--triage-summary-json",
        default="dev_artifacts/acceptance/V1_defect_triage_board_stage10_step2_part1.summary.json",
        help="Defect triage summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_defect_closure_report_latest.md",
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
    target = generate_defect_closure_report(
        version_label=args.version_label.strip() or "v1",
        triage_summary_json=Path(args.triage_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

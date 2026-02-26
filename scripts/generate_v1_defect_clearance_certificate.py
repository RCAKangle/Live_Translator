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


def evaluate_clearance(
    *,
    triage_summary: dict[str, object],
    closure_summary: dict[str, object],
) -> dict[str, object]:
    triage_status = str(triage_summary.get("triage_status", "blocked"))
    closure_status = str(closure_summary.get("closure_status", "blocked"))
    blocker_open_count = int(closure_summary.get("blocker_open_count", 0))
    issue_open_count = int(closure_summary.get("issue_open_count", 0))
    issue_total_count = int(closure_summary.get("issue_total_count", 0))

    blockers: list[str] = []
    if triage_status != "pass":
        blockers.append(f"triage_status is `{triage_status}`")
    if closure_status != "pass":
        blockers.append(f"closure_status is `{closure_status}`")
    if blocker_open_count > 0:
        blockers.append(f"blocker_open_count is {blocker_open_count}")
    if issue_open_count > 0:
        blockers.append(f"issue_open_count is {issue_open_count}")

    certificate_status = "pass" if not blockers else "blocked"
    return {
        "certificate_status": certificate_status,
        "triage_status": triage_status,
        "closure_status": closure_status,
        "issue_total_count": issue_total_count,
        "issue_open_count": issue_open_count,
        "blocker_open_count": blocker_open_count,
        "clearance_blockers": blockers,
    }


def build_certificate_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    triage_summary_path: Path,
    closure_summary_path: Path,
    clearance_result: dict[str, object],
) -> str:
    blockers = clearance_result.get("clearance_blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Defect Clearance Certificate

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Triage Summary: `{triage_summary_path}`
- Closure Summary: `{closure_summary_path}`

## Clearance Result
- certificate_status: `{clearance_result.get("certificate_status", "blocked")}`
- triage_status: `{clearance_result.get("triage_status", "blocked")}`
- closure_status: `{clearance_result.get("closure_status", "blocked")}`
- issue_total_count: `{clearance_result.get("issue_total_count", 0)}`
- issue_open_count: `{clearance_result.get("issue_open_count", 0)}`
- blocker_open_count: `{clearance_result.get("blocker_open_count", 0)}`

## Clearance Blockers
{blocker_lines}
"""


def generate_defect_clearance_certificate(
    *,
    version_label: str,
    triage_summary_json: Path,
    closure_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    triage_summary_path = _resolve_path(triage_summary_json)
    closure_summary_path = _resolve_path(closure_summary_json)
    triage_summary = _load_json(triage_summary_json)
    closure_summary = _load_json(closure_summary_json)

    clearance_result = evaluate_clearance(
        triage_summary=triage_summary,
        closure_summary=closure_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_certificate_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        triage_summary_path=triage_summary_path,
        closure_summary_path=closure_summary_path,
        clearance_result=clearance_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "triage_summary_path": str(triage_summary_path),
        "closure_summary_path": str(closure_summary_path),
        **clearance_result,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 defect clearance certificate.")
    parser.add_argument("--version-label", default="v1", help="Clearance certificate version label.")
    parser.add_argument(
        "--triage-summary-json",
        default="dev_artifacts/acceptance/V1_defect_triage_board_stage10_step2_part2.summary.json",
        help="Defect triage summary json path.",
    )
    parser.add_argument(
        "--closure-summary-json",
        default="dev_artifacts/acceptance/V1_defect_closure_report_stage10_step2_part2.summary.json",
        help="Defect closure summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_defect_clearance_certificate_latest.md",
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
    target = generate_defect_clearance_certificate(
        version_label=args.version_label.strip() or "v1",
        triage_summary_json=Path(args.triage_summary_json),
        closure_summary_json=Path(args.closure_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

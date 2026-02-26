from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_SECTIONS = (
    "## Functional Validation",
    "## Performance Validation",
    "## Limitations",
    "## Next Plan",
    "## Final Conclusion",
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


def _load_text(path: Path) -> str:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"text file not found: {resolved}")
    return resolved.read_text(encoding="utf-8-sig")


def inspect_required_sections(report_markdown: str) -> list[str]:
    return [section for section in REQUIRED_SECTIONS if section not in report_markdown]


def evaluate_review_packet(
    *,
    acceptance_summary: dict[str, object],
    report_markdown: str,
) -> dict[str, object]:
    acceptance_status = str(acceptance_summary.get("acceptance_status", "blocked"))
    blockers = acceptance_summary.get("acceptance_blockers", [])
    blocker_count = len(blockers) if isinstance(blockers, list) else 0
    scenario_metrics = acceptance_summary.get("scenario_metrics", [])
    scenario_metric_count = len(scenario_metrics) if isinstance(scenario_metrics, list) else 0

    missing_sections = inspect_required_sections(report_markdown)
    failed_checks: list[str] = []
    if acceptance_status != "pass":
        failed_checks.append(f"acceptance_status is `{acceptance_status}`")
    if blocker_count > 0:
        failed_checks.append(f"acceptance_blockers count is {blocker_count}")
    if scenario_metric_count < 3:
        failed_checks.append(f"scenario_metric_count is {scenario_metric_count}")
    if missing_sections:
        failed_checks.append(f"missing required sections: {', '.join(missing_sections)}")

    review_status = "pass" if not failed_checks else "blocked"
    return {
        "review_status": review_status,
        "signoff_recommended": review_status == "pass",
        "acceptance_status": acceptance_status,
        "acceptance_blocker_count": blocker_count,
        "scenario_metric_count": scenario_metric_count,
        "missing_section_count": len(missing_sections),
        "missing_sections": missing_sections,
        "failed_checks": failed_checks,
    }


def build_review_packet_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    acceptance_report_markdown_path: Path,
    acceptance_report_summary_path: Path,
    review_result: dict[str, object],
) -> str:
    missing_section_lines = review_result.get("missing_sections", [])
    if isinstance(missing_section_lines, list) and missing_section_lines:
        missing_sections_block = "\n".join(f"- {item}" for item in missing_section_lines)
    else:
        missing_sections_block = "- None"

    failed_checks = review_result.get("failed_checks", [])
    if isinstance(failed_checks, list) and failed_checks:
        failed_checks_block = "\n".join(f"- {item}" for item in failed_checks)
    else:
        failed_checks_block = "- None"

    return f"""# V1 Acceptance Review Packet

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Acceptance Report: `{acceptance_report_markdown_path}`
- Acceptance Summary: `{acceptance_report_summary_path}`

## Review Result
- review_status: `{review_result.get("review_status", "blocked")}`
- signoff_recommended: `{review_result.get("signoff_recommended", False)}`
- acceptance_status: `{review_result.get("acceptance_status", "blocked")}`
- acceptance_blocker_count: `{review_result.get("acceptance_blocker_count", 0)}`
- scenario_metric_count: `{review_result.get("scenario_metric_count", 0)}`
- missing_section_count: `{review_result.get("missing_section_count", 0)}`

## Missing Sections
{missing_sections_block}

## Failed Checks
{failed_checks_block}
"""


def generate_v1_acceptance_review_packet(
    *,
    version_label: str,
    acceptance_report_markdown: Path,
    acceptance_report_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    acceptance_report_markdown_path = _resolve_path(acceptance_report_markdown)
    acceptance_report_summary_path = _resolve_path(acceptance_report_summary_json)
    report_markdown = _load_text(acceptance_report_markdown)
    acceptance_summary = _load_json(acceptance_report_summary_json)

    review_result = evaluate_review_packet(
        acceptance_summary=acceptance_summary,
        report_markdown=report_markdown,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_review_packet_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        acceptance_report_markdown_path=acceptance_report_markdown_path,
        acceptance_report_summary_path=acceptance_report_summary_path,
        review_result=review_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "acceptance_report_markdown_path": str(acceptance_report_markdown_path),
        "acceptance_report_summary_path": str(acceptance_report_summary_path),
        **review_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance review packet.")
    parser.add_argument("--version-label", default="v1", help="Review packet version label.")
    parser.add_argument(
        "--acceptance-report-markdown",
        default="dev_artifacts/acceptance/V1_acceptance_report_stage10_step3_part1.md",
        help="Acceptance report markdown path.",
    )
    parser.add_argument(
        "--acceptance-report-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_report_stage10_step3_part1.summary.json",
        help="Acceptance report summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_review_packet_latest.md",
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
    target = generate_v1_acceptance_review_packet(
        version_label=args.version_label.strip() or "v1",
        acceptance_report_markdown=Path(args.acceptance_report_markdown),
        acceptance_report_summary_json=Path(args.acceptance_report_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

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


def evaluate_signoff_decision(
    *,
    acceptance_summary: dict[str, object],
    review_summary: dict[str, object],
    clearance_summary: dict[str, object],
) -> dict[str, object]:
    acceptance_status = str(acceptance_summary.get("acceptance_status", "blocked"))
    review_status = str(review_summary.get("review_status", "blocked"))
    signoff_recommended = bool(review_summary.get("signoff_recommended", False))
    certificate_status = str(clearance_summary.get("certificate_status", "blocked"))
    blocker_open_count = int(clearance_summary.get("blocker_open_count", 0))
    issue_open_count = int(clearance_summary.get("issue_open_count", 0))

    blockers: list[str] = []
    if acceptance_status != "pass":
        blockers.append(f"acceptance_status is `{acceptance_status}`")
    if review_status != "pass":
        blockers.append(f"review_status is `{review_status}`")
    if not signoff_recommended:
        blockers.append("signoff_recommended is false")
    if certificate_status != "pass":
        blockers.append(f"certificate_status is `{certificate_status}`")
    if blocker_open_count > 0:
        blockers.append(f"blocker_open_count is {blocker_open_count}")
    if issue_open_count > 0:
        blockers.append(f"issue_open_count is {issue_open_count}")

    signoff_status = "pass" if not blockers else "blocked"
    return {
        "signoff_status": signoff_status,
        "release_ready": signoff_status == "pass",
        "acceptance_status": acceptance_status,
        "review_status": review_status,
        "signoff_recommended": signoff_recommended,
        "certificate_status": certificate_status,
        "blocker_open_count": blocker_open_count,
        "issue_open_count": issue_open_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_signoff_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    acceptance_summary_path: Path,
    review_summary_path: Path,
    clearance_summary_path: Path,
    signoff_result: dict[str, object],
) -> str:
    blockers = signoff_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1 Acceptance Signoff Decision

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Acceptance Summary: `{acceptance_summary_path}`
- Review Packet Summary: `{review_summary_path}`
- Clearance Summary: `{clearance_summary_path}`

## Signoff Result
- signoff_status: `{signoff_result.get("signoff_status", "blocked")}`
- release_ready: `{signoff_result.get("release_ready", False)}`
- acceptance_status: `{signoff_result.get("acceptance_status", "blocked")}`
- review_status: `{signoff_result.get("review_status", "blocked")}`
- signoff_recommended: `{signoff_result.get("signoff_recommended", False)}`
- certificate_status: `{signoff_result.get("certificate_status", "blocked")}`
- blocker_open_count: `{signoff_result.get("blocker_open_count", 0)}`
- issue_open_count: `{signoff_result.get("issue_open_count", 0)}`
- blocker_count: `{signoff_result.get("blocker_count", 0)}`

## Blockers
{blocker_lines}
"""


def generate_v1_acceptance_signoff_decision(
    *,
    version_label: str,
    acceptance_summary_json: Path,
    review_summary_json: Path,
    clearance_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    acceptance_summary_path = _resolve_path(acceptance_summary_json)
    review_summary_path = _resolve_path(review_summary_json)
    clearance_summary_path = _resolve_path(clearance_summary_json)
    acceptance_summary = _load_json(acceptance_summary_json)
    review_summary = _load_json(review_summary_json)
    clearance_summary = _load_json(clearance_summary_json)

    signoff_result = evaluate_signoff_decision(
        acceptance_summary=acceptance_summary,
        review_summary=review_summary,
        clearance_summary=clearance_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_signoff_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        acceptance_summary_path=acceptance_summary_path,
        review_summary_path=review_summary_path,
        clearance_summary_path=clearance_summary_path,
        signoff_result=signoff_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "acceptance_summary_path": str(acceptance_summary_path),
        "review_summary_path": str(review_summary_path),
        "clearance_summary_path": str(clearance_summary_path),
        **signoff_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance signoff decision.")
    parser.add_argument("--version-label", default="v1", help="Signoff decision version label.")
    parser.add_argument(
        "--acceptance-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_report_stage10_step3_part1.summary.json",
        help="Acceptance report summary json path.",
    )
    parser.add_argument(
        "--review-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_review_packet_stage10_step3_part2.summary.json",
        help="Acceptance review packet summary json path.",
    )
    parser.add_argument(
        "--clearance-summary-json",
        default="dev_artifacts/acceptance/V1_defect_clearance_certificate_stage10_step3_part1.summary.json",
        help="Defect clearance certificate summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_signoff_decision_latest.md",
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
    target = generate_v1_acceptance_signoff_decision(
        version_label=args.version_label.strip() or "v1",
        acceptance_summary_json=Path(args.acceptance_summary_json),
        review_summary_json=Path(args.review_summary_json),
        clearance_summary_json=Path(args.clearance_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

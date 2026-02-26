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


def evaluate_step1_readiness(
    *,
    checklist_summary: dict[str, object],
    coverage_summary: dict[str, object],
    gate_summary: dict[str, object],
) -> dict[str, object]:
    checklist_total = int(checklist_summary.get("total_item_count", 0))
    coverage_total = int(coverage_summary.get("total_item_count", 0))
    ready_item_count = int(coverage_summary.get("ready_item_count", 0))
    missing_evidence_count = int(coverage_summary.get("missing_evidence_count", 0))
    gate_status = str(gate_summary.get("gate_status", "blocked"))

    blocking_reasons: list[str] = []
    if checklist_total != coverage_total:
        blocking_reasons.append(
            f"Checklist/Coverage total mismatch: checklist={checklist_total}, coverage={coverage_total}."
        )
    if missing_evidence_count > 0:
        blocking_reasons.append(f"Coverage missing evidence count is {missing_evidence_count}.")
    if gate_status != "pass":
        blocking_reasons.append(f"Blocker gate status is `{gate_status}`.")

    step1_status = "pass" if not blocking_reasons else "blocked"
    return {
        "step1_status": step1_status,
        "checklist_total_item_count": checklist_total,
        "coverage_total_item_count": coverage_total,
        "ready_item_count": ready_item_count,
        "missing_evidence_count": missing_evidence_count,
        "gate_status": gate_status,
        "blocking_reasons": blocking_reasons,
    }


def build_step1_report_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    checklist_summary_path: Path,
    coverage_summary_path: Path,
    gate_summary_path: Path,
    readiness: dict[str, object],
) -> str:
    reasons = readiness.get("blocking_reasons", [])
    reasons_section = "- None" if not reasons else "\n".join(f"- {item}" for item in reasons)

    return f"""# V1 Acceptance Step1 Readiness Report

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`

## Input Summaries
- Checklist: `{checklist_summary_path}`
- Coverage Matrix: `{coverage_summary_path}`
- Blocker Gate: `{gate_summary_path}`

## Readiness Result
- step1_status: `{readiness.get("step1_status", "blocked")}`
- checklist_total_item_count: `{readiness.get("checklist_total_item_count", 0)}`
- coverage_total_item_count: `{readiness.get("coverage_total_item_count", 0)}`
- ready_item_count: `{readiness.get("ready_item_count", 0)}`
- missing_evidence_count: `{readiness.get("missing_evidence_count", 0)}`
- gate_status: `{readiness.get("gate_status", "blocked")}`

## Blocking Reasons
{reasons_section}
"""


def generate_step1_report(
    *,
    version_label: str,
    checklist_summary_json: Path,
    coverage_summary_json: Path,
    gate_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    checklist_summary_path = _resolve_path(checklist_summary_json)
    coverage_summary_path = _resolve_path(coverage_summary_json)
    gate_summary_path = _resolve_path(gate_summary_json)
    checklist_summary = _load_json(checklist_summary_json)
    coverage_summary = _load_json(coverage_summary_json)
    gate_summary = _load_json(gate_summary_json)

    readiness = evaluate_step1_readiness(
        checklist_summary=checklist_summary,
        coverage_summary=coverage_summary,
        gate_summary=gate_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_step1_report_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        checklist_summary_path=checklist_summary_path,
        coverage_summary_path=coverage_summary_path,
        gate_summary_path=gate_summary_path,
        readiness=readiness,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "checklist_summary_path": str(checklist_summary_path),
        "coverage_summary_path": str(coverage_summary_path),
        "gate_summary_path": str(gate_summary_path),
        **readiness,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance step1 readiness report.")
    parser.add_argument("--version-label", default="v1", help="Readiness report version label.")
    parser.add_argument(
        "--checklist-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part3.summary.json",
        help="Checklist summary json path.",
    )
    parser.add_argument(
        "--coverage-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part3.summary.json",
        help="Coverage summary json path.",
    )
    parser.add_argument(
        "--gate-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_blocker_gate_stage10_step1_part3.summary.json",
        help="Blocker gate summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_step1_readiness_latest.md",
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
    target = generate_step1_report(
        version_label=args.version_label.strip() or "v1",
        checklist_summary_json=Path(args.checklist_summary_json),
        coverage_summary_json=Path(args.coverage_summary_json),
        gate_summary_json=Path(args.gate_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

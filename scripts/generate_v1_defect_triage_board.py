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


def derive_default_issues(
    *,
    readiness_summary: dict[str, object],
    manifest_summary: dict[str, object],
) -> list[dict[str, object]]:
    issues: list[dict[str, object]] = []
    step1_status = str(readiness_summary.get("step1_status", "blocked"))
    gate_status = str(readiness_summary.get("gate_status", "blocked"))
    missing_evidence = int(manifest_summary.get("missing_evidence_count", 0))

    if step1_status != "pass":
        issues.append(
            {
                "id": "V1-STEP1-READINESS",
                "severity": "blocker",
                "status": "open",
                "title": "Step1 readiness is not pass.",
                "source": "step1_readiness_summary",
                "suggestion": "Complete missing evidence and re-run step1 readiness pipeline.",
            }
        )
    if gate_status != "pass":
        issues.append(
            {
                "id": "V1-STEP1-GATE",
                "severity": "blocker",
                "status": "open",
                "title": "Blocker gate status is not pass.",
                "source": "step1_readiness_summary",
                "suggestion": "Review gate blocker reasons and clear all blocker items.",
            }
        )
    if missing_evidence > 0:
        issues.append(
            {
                "id": "V1-MANIFEST-MISSING-EVIDENCE",
                "severity": "blocker",
                "status": "open",
                "title": f"Manifest has {missing_evidence} missing evidence path(s).",
                "source": "step1_manifest_summary",
                "suggestion": "Restore missing files and verify manifest again.",
            }
        )
    return issues


def evaluate_triage(issues: list[dict[str, object]]) -> dict[str, object]:
    severity_order = ("blocker", "high", "medium", "low")
    counts: dict[str, int] = {key: 0 for key in severity_order}
    blocker_open_count = 0
    open_count = 0
    for issue in issues:
        severity = str(issue.get("severity", "low")).lower()
        status = str(issue.get("status", "open")).lower()
        if severity not in counts:
            counts[severity] = 0
        counts[severity] += 1
        if status == "open":
            open_count += 1
            if severity == "blocker":
                blocker_open_count += 1

    triage_status = "pass" if blocker_open_count == 0 else "blocked"
    return {
        "triage_status": triage_status,
        "issue_total_count": len(issues),
        "issue_open_count": open_count,
        "blocker_open_count": blocker_open_count,
        "severity_counts": counts,
    }


def build_triage_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    readiness_summary_path: Path,
    manifest_summary_path: Path,
    triage_result: dict[str, object],
    issues: list[dict[str, object]],
) -> str:
    if issues:
        issue_rows = "\n".join(
            f"| {item.get('id', '')} | {item.get('severity', '')} | {item.get('status', '')} | {item.get('title', '')} | {item.get('source', '')} | {item.get('suggestion', '')} |"
            for item in issues
        )
    else:
        issue_rows = "| - | - | - | No open issue. | - | - |"

    severity_counts = triage_result.get("severity_counts", {})
    return f"""# V1 Defect Triage Board

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Readiness Summary: `{readiness_summary_path}`
- Manifest Summary: `{manifest_summary_path}`

## Triage Result
- triage_status: `{triage_result.get("triage_status", "blocked")}`
- issue_total_count: `{triage_result.get("issue_total_count", 0)}`
- issue_open_count: `{triage_result.get("issue_open_count", 0)}`
- blocker_open_count: `{triage_result.get("blocker_open_count", 0)}`
- severity_counts.blocker: `{severity_counts.get("blocker", 0)}`
- severity_counts.high: `{severity_counts.get("high", 0)}`
- severity_counts.medium: `{severity_counts.get("medium", 0)}`
- severity_counts.low: `{severity_counts.get("low", 0)}`

## Issue Table
| ID | Severity | Status | Title | Source | Suggestion |
| --- | --- | --- | --- | --- | --- |
{issue_rows}
"""


def generate_defect_triage_board(
    *,
    version_label: str,
    readiness_summary_json: Path,
    manifest_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    readiness_summary_path = _resolve_path(readiness_summary_json)
    manifest_summary_path = _resolve_path(manifest_summary_json)
    readiness_summary = _load_json(readiness_summary_json)
    manifest_summary = _load_json(manifest_summary_json)

    issues = derive_default_issues(
        readiness_summary=readiness_summary,
        manifest_summary=manifest_summary,
    )
    triage_result = evaluate_triage(issues)
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_triage_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        readiness_summary_path=readiness_summary_path,
        manifest_summary_path=manifest_summary_path,
        triage_result=triage_result,
        issues=issues,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "readiness_summary_path": str(readiness_summary_path),
        "manifest_summary_path": str(manifest_summary_path),
        **triage_result,
        "issues": issues,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 defect triage board.")
    parser.add_argument("--version-label", default="v1", help="Defect triage board version label.")
    parser.add_argument(
        "--readiness-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_step1_readiness_stage10_step1_part5.summary.json",
        help="Step1 readiness summary json path.",
    )
    parser.add_argument(
        "--manifest-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_step1_manifest_stage10_step1_part5.summary.json",
        help="Step1 manifest summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_defect_triage_board_latest.md",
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
    target = generate_defect_triage_board(
        version_label=args.version_label.strip() or "v1",
        readiness_summary_json=Path(args.readiness_summary_json),
        manifest_summary_json=Path(args.manifest_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

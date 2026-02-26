from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("live", "video", "meeting")


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _load_json(path: Path) -> dict[str, object]:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"json file not found: {resolved}")
    return json.loads(resolved.read_text(encoding="utf-8-sig"))


def load_scenario_metrics(scenario_reports_dir: Path) -> list[dict[str, object]]:
    resolved_dir = _resolve_path(scenario_reports_dir)
    metrics: list[dict[str, object]] = []
    for scenario in SCENARIOS:
        report_path = resolved_dir / f"{scenario}_report.json"
        if not report_path.exists():
            raise FileNotFoundError(f"scenario report not found: {report_path}")
        payload = json.loads(report_path.read_text(encoding="utf-8-sig"))
        report_metrics = payload.get("metrics", {})
        metrics.append(
            {
                "scenario": scenario,
                "report_path": str(report_path),
                "sample_count": int(payload.get("sample_count", 0)),
                "exact_match_rate": float(report_metrics.get("exact_match_rate", 0.0)),
                "avg_char_f1": float(report_metrics.get("avg_char_f1", 0.0)),
                "avg_length_ratio": float(report_metrics.get("avg_length_ratio", 0.0)),
                "below_threshold_rate": float(report_metrics.get("below_threshold_rate", 1.0)),
                "quality_threshold": float(report_metrics.get("quality_threshold", 0.0)),
            }
        )
    return metrics


def evaluate_acceptance_result(
    *,
    readiness_summary: dict[str, object],
    clearance_summary: dict[str, object],
    scenario_metrics: list[dict[str, object]],
) -> dict[str, object]:
    step1_status = str(readiness_summary.get("step1_status", "blocked"))
    gate_status = str(readiness_summary.get("gate_status", "blocked"))
    coverage_ready_count = int(readiness_summary.get("ready_item_count", 0))
    coverage_total_count = int(readiness_summary.get("coverage_total_item_count", 0))
    missing_evidence_count = int(readiness_summary.get("missing_evidence_count", 0))

    certificate_status = str(clearance_summary.get("certificate_status", "blocked"))
    blocker_open_count = int(clearance_summary.get("blocker_open_count", 0))
    issue_open_count = int(clearance_summary.get("issue_open_count", 0))

    average_char_f1 = (
        sum(float(item.get("avg_char_f1", 0.0)) for item in scenario_metrics) / len(scenario_metrics)
        if scenario_metrics
        else 0.0
    )
    worst_char_f1 = min(float(item.get("avg_char_f1", 0.0)) for item in scenario_metrics) if scenario_metrics else 0.0
    max_below_threshold_rate = (
        max(float(item.get("below_threshold_rate", 1.0)) for item in scenario_metrics) if scenario_metrics else 1.0
    )

    blockers: list[str] = []
    if step1_status != "pass":
        blockers.append(f"step1_status is `{step1_status}`")
    if gate_status != "pass":
        blockers.append(f"gate_status is `{gate_status}`")
    if certificate_status != "pass":
        blockers.append(f"certificate_status is `{certificate_status}`")
    if blocker_open_count > 0:
        blockers.append(f"blocker_open_count is {blocker_open_count}")
    if issue_open_count > 0:
        blockers.append(f"issue_open_count is {issue_open_count}")
    if missing_evidence_count > 0:
        blockers.append(f"missing_evidence_count is {missing_evidence_count}")
    if max_below_threshold_rate > 0:
        blockers.append(f"max_below_threshold_rate is {max_below_threshold_rate}")

    acceptance_status = "pass" if not blockers else "blocked"
    return {
        "acceptance_status": acceptance_status,
        "step1_status": step1_status,
        "gate_status": gate_status,
        "coverage_ready_count": coverage_ready_count,
        "coverage_total_count": coverage_total_count,
        "missing_evidence_count": missing_evidence_count,
        "certificate_status": certificate_status,
        "blocker_open_count": blocker_open_count,
        "issue_open_count": issue_open_count,
        "average_char_f1": round(average_char_f1, 4),
        "worst_char_f1": round(worst_char_f1, 4),
        "max_below_threshold_rate": round(max_below_threshold_rate, 4),
        "acceptance_blockers": blockers,
    }


def build_acceptance_report_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    readiness_summary_path: Path,
    clearance_summary_path: Path,
    scenario_reports_dir: Path,
    scenario_metrics: list[dict[str, object]],
    acceptance_result: dict[str, object],
) -> str:
    metric_rows = "\n".join(
        f"| {item['scenario']} | {item['sample_count']} | {item['exact_match_rate']:.4f} | {item['avg_char_f1']:.4f} | {item['avg_length_ratio']:.4f} | {item['below_threshold_rate']:.4f} |"
        for item in scenario_metrics
    )
    blockers = acceptance_result.get("acceptance_blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    limitations = "\n".join(
        [
            "- Current release targets Windows desktop runtime.",
            "- API mode requires valid provider key configuration before real-time session run.",
            "- Local mode requires Ollama runtime and model readiness.",
        ]
    )
    next_plan = "\n".join(
        [
            "- Add application-level audio source routing options.",
            "- Expand export formats with SRT/JSON.",
            "- Improve local ASR quality and startup guidance.",
        ]
    )

    return f"""# V1 Acceptance Report

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Readiness Summary: `{readiness_summary_path}`
- Clearance Summary: `{clearance_summary_path}`
- Scenario Reports Dir: `{scenario_reports_dir}`

## Functional Validation
- step1_status: `{acceptance_result.get("step1_status", "blocked")}`
- gate_status: `{acceptance_result.get("gate_status", "blocked")}`
- coverage_ready_count: `{acceptance_result.get("coverage_ready_count", 0)}`
- coverage_total_count: `{acceptance_result.get("coverage_total_count", 0)}`
- missing_evidence_count: `{acceptance_result.get("missing_evidence_count", 0)}`
- certificate_status: `{acceptance_result.get("certificate_status", "blocked")}`
- blocker_open_count: `{acceptance_result.get("blocker_open_count", 0)}`
- issue_open_count: `{acceptance_result.get("issue_open_count", 0)}`

## Performance Validation
| Scenario | Samples | Exact Match Rate | Avg Char F1 | Avg Length Ratio | Below Threshold Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
{metric_rows}
- average_char_f1: `{acceptance_result.get("average_char_f1", 0.0)}`
- worst_char_f1: `{acceptance_result.get("worst_char_f1", 0.0)}`
- max_below_threshold_rate: `{acceptance_result.get("max_below_threshold_rate", 1.0)}`

## Limitations
{limitations}

## Next Plan
{next_plan}

## Final Conclusion
- acceptance_status: `{acceptance_result.get("acceptance_status", "blocked")}`
- blockers:
{blocker_lines}
"""


def generate_v1_acceptance_report(
    *,
    version_label: str,
    readiness_summary_json: Path,
    clearance_summary_json: Path,
    scenario_reports_dir: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    readiness_summary_path = _resolve_path(readiness_summary_json)
    clearance_summary_path = _resolve_path(clearance_summary_json)
    scenario_dir = _resolve_path(scenario_reports_dir)
    readiness_summary = _load_json(readiness_summary_json)
    clearance_summary = _load_json(clearance_summary_json)
    scenario_metrics = load_scenario_metrics(scenario_reports_dir)

    acceptance_result = evaluate_acceptance_result(
        readiness_summary=readiness_summary,
        clearance_summary=clearance_summary,
        scenario_metrics=scenario_metrics,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_acceptance_report_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        readiness_summary_path=readiness_summary_path,
        clearance_summary_path=clearance_summary_path,
        scenario_reports_dir=scenario_dir,
        scenario_metrics=scenario_metrics,
        acceptance_result=acceptance_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "readiness_summary_path": str(readiness_summary_path),
        "clearance_summary_path": str(clearance_summary_path),
        "scenario_reports_dir": str(scenario_dir),
        "scenario_metrics": scenario_metrics,
        **acceptance_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance report.")
    parser.add_argument("--version-label", default="v1", help="Acceptance report version label.")
    parser.add_argument(
        "--readiness-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_step1_readiness_stage10_step2_part3.summary.json",
        help="Step1 readiness summary json path.",
    )
    parser.add_argument(
        "--clearance-summary-json",
        default="dev_artifacts/acceptance/V1_defect_clearance_certificate_stage10_step2_part3.summary.json",
        help="Defect clearance certificate summary json path.",
    )
    parser.add_argument(
        "--scenario-reports-dir",
        default="dev_artifacts/manual_tests/results/stage8_step4",
        help="Directory containing live/video/meeting scenario report json files.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_report_latest.md",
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
    target = generate_v1_acceptance_report(
        version_label=args.version_label.strip() or "v1",
        readiness_summary_json=Path(args.readiness_summary_json),
        clearance_summary_json=Path(args.clearance_summary_json),
        scenario_reports_dir=Path(args.scenario_reports_dir),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

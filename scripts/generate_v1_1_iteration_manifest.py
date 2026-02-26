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


def _paired_markdown(summary_path: Path) -> Path:
    name = summary_path.name
    if name.endswith(".summary.json"):
        return summary_path.with_name(name.replace(".summary.json", ".md"))
    return summary_path.with_suffix(".md")


def build_required_artifacts(
    *,
    summary_paths: dict[str, Path],
) -> list[dict[str, object]]:
    artifacts: list[dict[str, object]] = []
    for artifact_id, summary_path in summary_paths.items():
        summary_exists = summary_path.exists()
        markdown_path = _paired_markdown(summary_path)
        markdown_exists = markdown_path.exists()
        artifacts.append(
            {
                "artifact_id": artifact_id,
                "summary_path": str(summary_path),
                "summary_exists": summary_exists,
                "markdown_path": str(markdown_path),
                "markdown_exists": markdown_exists,
                "artifact_status": "ready" if summary_exists and markdown_exists else "missing",
            }
        )
    return artifacts


def evaluate_iteration_manifest(
    *,
    backlog_summary: dict[str, object],
    milestone_summary: dict[str, object],
    risk_summary: dict[str, object],
    sequence_summary: dict[str, object],
    kickoff_summary: dict[str, object],
    execution_brief_summary: dict[str, object],
    owner_matrix_summary: dict[str, object],
    artifacts: list[dict[str, object]],
) -> dict[str, object]:
    backlog_status = str(backlog_summary.get("backlog_status", "blocked"))
    plan_status = str(milestone_summary.get("plan_status", "blocked"))
    register_status = str(risk_summary.get("register_status", "blocked"))
    sequence_status = str(sequence_summary.get("sequence_status", "blocked"))
    kickoff_status = str(kickoff_summary.get("kickoff_status", "blocked"))
    start_decision = str(execution_brief_summary.get("start_decision", "hold"))
    matrix_status = str(owner_matrix_summary.get("matrix_status", "blocked"))

    missing_artifacts = [item for item in artifacts if str(item.get("artifact_status", "")) != "ready"]
    missing_artifact_count = len(missing_artifacts)

    blockers: list[str] = []
    if backlog_status != "ready":
        blockers.append(f"backlog_status is `{backlog_status}`")
    if plan_status != "ready":
        blockers.append(f"plan_status is `{plan_status}`")
    if register_status != "ready":
        blockers.append(f"register_status is `{register_status}`")
    if sequence_status != "ready":
        blockers.append(f"sequence_status is `{sequence_status}`")
    if kickoff_status != "ready":
        blockers.append(f"kickoff_status is `{kickoff_status}`")
    if start_decision != "go":
        blockers.append(f"start_decision is `{start_decision}`")
    if matrix_status != "ready":
        blockers.append(f"matrix_status is `{matrix_status}`")
    if missing_artifact_count > 0:
        blockers.append(f"missing_artifact_count is {missing_artifact_count}")

    manifest_status = "ready" if not blockers else "blocked"
    return {
        "manifest_status": manifest_status,
        "backlog_status": backlog_status,
        "plan_status": plan_status,
        "register_status": register_status,
        "sequence_status": sequence_status,
        "kickoff_status": kickoff_status,
        "start_decision": start_decision,
        "matrix_status": matrix_status,
        "required_artifact_count": len(artifacts),
        "missing_artifact_count": missing_artifact_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_iteration_manifest_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    manifest_result: dict[str, object],
    artifacts: list[dict[str, object]],
) -> str:
    artifact_rows = "\n".join(
        f"| {item['artifact_id']} | {item['artifact_status']} | {item['summary_exists']} | {item['markdown_exists']} | {item['summary_path']} | {item['markdown_path']} |"
        for item in artifacts
    )
    blockers = manifest_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Iteration Manifest

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`

## Manifest Readiness
- manifest_status: `{manifest_result.get("manifest_status", "blocked")}`
- backlog_status: `{manifest_result.get("backlog_status", "blocked")}`
- plan_status: `{manifest_result.get("plan_status", "blocked")}`
- register_status: `{manifest_result.get("register_status", "blocked")}`
- sequence_status: `{manifest_result.get("sequence_status", "blocked")}`
- kickoff_status: `{manifest_result.get("kickoff_status", "blocked")}`
- start_decision: `{manifest_result.get("start_decision", "hold")}`
- matrix_status: `{manifest_result.get("matrix_status", "blocked")}`
- required_artifact_count: `{manifest_result.get("required_artifact_count", 0)}`
- missing_artifact_count: `{manifest_result.get("missing_artifact_count", 0)}`
- blocker_count: `{manifest_result.get("blocker_count", 0)}`

## Required Artifacts
| Artifact ID | Status | Summary Exists | Markdown Exists | Summary Path | Markdown Path |
| --- | --- | --- | --- | --- | --- |
{artifact_rows}

## Blockers
{blocker_lines}
"""


def generate_v1_1_iteration_manifest(
    *,
    version_label: str,
    backlog_summary_json: Path,
    milestone_summary_json: Path,
    risk_summary_json: Path,
    sequence_summary_json: Path,
    kickoff_summary_json: Path,
    execution_brief_summary_json: Path,
    owner_matrix_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    summary_paths = {
        "BACKLOG": _resolve_path(backlog_summary_json),
        "MILESTONE_PLAN": _resolve_path(milestone_summary_json),
        "RISK_REGISTER": _resolve_path(risk_summary_json),
        "DELIVERY_SEQUENCE": _resolve_path(sequence_summary_json),
        "KICKOFF_CHECKLIST": _resolve_path(kickoff_summary_json),
        "EXECUTION_BRIEF": _resolve_path(execution_brief_summary_json),
        "OWNER_ACTION_MATRIX": _resolve_path(owner_matrix_summary_json),
    }

    backlog_summary = _load_json(backlog_summary_json)
    milestone_summary = _load_json(milestone_summary_json)
    risk_summary = _load_json(risk_summary_json)
    sequence_summary = _load_json(sequence_summary_json)
    kickoff_summary = _load_json(kickoff_summary_json)
    execution_brief_summary = _load_json(execution_brief_summary_json)
    owner_matrix_summary = _load_json(owner_matrix_summary_json)

    artifacts = build_required_artifacts(summary_paths=summary_paths)
    manifest_result = evaluate_iteration_manifest(
        backlog_summary=backlog_summary,
        milestone_summary=milestone_summary,
        risk_summary=risk_summary,
        sequence_summary=sequence_summary,
        kickoff_summary=kickoff_summary,
        execution_brief_summary=execution_brief_summary,
        owner_matrix_summary=owner_matrix_summary,
        artifacts=artifacts,
    )

    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_iteration_manifest_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        manifest_result=manifest_result,
        artifacts=artifacts,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        **manifest_result,
        "artifacts": artifacts,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 iteration manifest.")
    parser.add_argument("--version-label", default="v1.1", help="Iteration manifest version label.")
    parser.add_argument(
        "--backlog-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_backlog_stage10_step5_part1.summary.json",
        help="V1.1 backlog summary json path.",
    )
    parser.add_argument(
        "--milestone-summary-json",
        default="dev_artifacts/roadmap/V1_1_milestone_plan_stage10_step5_part2.summary.json",
        help="V1.1 milestone plan summary json path.",
    )
    parser.add_argument(
        "--risk-summary-json",
        default="dev_artifacts/roadmap/V1_1_risk_register_stage10_step5_part3.summary.json",
        help="V1.1 risk register summary json path.",
    )
    parser.add_argument(
        "--sequence-summary-json",
        default="dev_artifacts/roadmap/V1_1_delivery_sequence_stage10_step5_part4.summary.json",
        help="V1.1 delivery sequence summary json path.",
    )
    parser.add_argument(
        "--kickoff-summary-json",
        default="dev_artifacts/roadmap/V1_1_kickoff_checklist_stage10_step5_part5.summary.json",
        help="V1.1 kickoff checklist summary json path.",
    )
    parser.add_argument(
        "--execution-brief-summary-json",
        default="dev_artifacts/roadmap/V1_1_execution_brief_stage10_step5_part6.summary.json",
        help="V1.1 execution brief summary json path.",
    )
    parser.add_argument(
        "--owner-matrix-summary-json",
        default="dev_artifacts/roadmap/V1_1_owner_action_matrix_stage10_step5_part7.summary.json",
        help="V1.1 owner action matrix summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_iteration_manifest_latest.md",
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
    target = generate_v1_1_iteration_manifest(
        version_label=args.version_label.strip() or "v1.1",
        backlog_summary_json=Path(args.backlog_summary_json),
        milestone_summary_json=Path(args.milestone_summary_json),
        risk_summary_json=Path(args.risk_summary_json),
        sequence_summary_json=Path(args.sequence_summary_json),
        kickoff_summary_json=Path(args.kickoff_summary_json),
        execution_brief_summary_json=Path(args.execution_brief_summary_json),
        owner_matrix_summary_json=Path(args.owner_matrix_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

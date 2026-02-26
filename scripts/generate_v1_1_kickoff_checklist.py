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


def _build_check_item(
    *,
    check_id: str,
    title: str,
    owner: str,
    passed: bool,
    evidence: str,
) -> dict[str, object]:
    return {
        "check_id": check_id,
        "title": title,
        "owner": owner,
        "status": "pass" if passed else "blocked",
        "evidence": evidence,
    }


def build_kickoff_checklist(
    *,
    sequence_summary: dict[str, object],
    risk_summary: dict[str, object],
) -> list[dict[str, object]]:
    phases_raw = sequence_summary.get("phases", [])
    phases = phases_raw if isinstance(phases_raw, list) else []
    phase_ids = {
        str(item.get("phase_id", ""))
        for item in phases
        if isinstance(item, dict) and str(item.get("phase_id", "")).strip()
    }

    missing_dependencies: list[str] = []
    for item in phases:
        if not isinstance(item, dict):
            continue
        phase_id = str(item.get("phase_id", ""))
        depends_on_raw = item.get("depends_on", [])
        depends_on = depends_on_raw if isinstance(depends_on_raw, list) else []
        for dependency in depends_on:
            dep_id = str(dependency)
            if dep_id not in phase_ids:
                missing_dependencies.append(f"{phase_id}->{dep_id}")

    sequence_status = str(sequence_summary.get("sequence_status", "blocked"))
    sequence_blocker_count = int(sequence_summary.get("blocker_count", 1))
    phase_count = int(sequence_summary.get("phase_count", 0))
    non_empty_phase_count = int(sequence_summary.get("non_empty_phase_count", 0))

    register_status = str(risk_summary.get("register_status", "blocked"))
    total_risk_count = int(risk_summary.get("total_risk_count", 0))
    high_risk_count = int(risk_summary.get("high_risk_count", 0))
    mitigation_missing_count = int(risk_summary.get("mitigation_missing_count", 1))
    owner_missing_count = int(risk_summary.get("owner_missing_count", 1))

    return [
        _build_check_item(
            check_id="KICKOFF_SEQUENCE_GATE",
            title="交付顺序门禁通过",
            owner="pm",
            passed=sequence_status == "ready" and sequence_blocker_count == 0,
            evidence=f"sequence_status={sequence_status}, blocker_count={sequence_blocker_count}",
        ),
        _build_check_item(
            check_id="KICKOFF_PHASE_COVERAGE",
            title="阶段覆盖完整",
            owner="pm",
            passed=phase_count > 0 and non_empty_phase_count == phase_count,
            evidence=f"phase_count={phase_count}, non_empty_phase_count={non_empty_phase_count}",
        ),
        _build_check_item(
            check_id="KICKOFF_DEPENDENCY_GRAPH",
            title="依赖关系可解析",
            owner="tech_lead",
            passed=len(missing_dependencies) == 0,
            evidence=(
                "dependency graph ok"
                if not missing_dependencies
                else f"missing_dependencies={','.join(missing_dependencies)}"
            ),
        ),
        _build_check_item(
            check_id="KICKOFF_RISK_REGISTER_READY",
            title="风险登记册就绪",
            owner="qa",
            passed=register_status == "ready" and total_risk_count > 0,
            evidence=f"register_status={register_status}, total_risk_count={total_risk_count}",
        ),
        _build_check_item(
            check_id="KICKOFF_RISK_ACTIONABLE",
            title="风险责任与缓解措施齐备",
            owner="qa",
            passed=mitigation_missing_count == 0 and owner_missing_count == 0,
            evidence=(
                f"high_risk_count={high_risk_count}, "
                f"mitigation_missing_count={mitigation_missing_count}, "
                f"owner_missing_count={owner_missing_count}"
            ),
        ),
    ]


def evaluate_kickoff_status(
    *,
    sequence_summary: dict[str, object],
    risk_summary: dict[str, object],
    checklist_items: list[dict[str, object]],
) -> dict[str, object]:
    sequence_status = str(sequence_summary.get("sequence_status", "blocked"))
    register_status = str(risk_summary.get("register_status", "blocked"))

    blocked_items = [item for item in checklist_items if str(item.get("status")) != "pass"]
    blockers = [f"{item.get('check_id')} blocked: {item.get('evidence')}" for item in blocked_items]
    kickoff_status = "ready" if not blockers else "blocked"

    return {
        "kickoff_status": kickoff_status,
        "sequence_status": sequence_status,
        "register_status": register_status,
        "checklist_item_count": len(checklist_items),
        "passed_item_count": len(checklist_items) - len(blocked_items),
        "failed_item_count": len(blocked_items),
        "high_risk_count": int(risk_summary.get("high_risk_count", 0)),
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_kickoff_checklist_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    sequence_summary_path: Path,
    risk_summary_path: Path,
    checklist_result: dict[str, object],
    checklist_items: list[dict[str, object]],
) -> str:
    checklist_rows = "\n".join(
        f"| {item['check_id']} | {item['title']} | {item['owner']} | {item['status']} | {item['evidence']} |"
        for item in checklist_items
    )
    checklist_details = "\n".join(
        "\n".join(
            [
                f"### {item['check_id']} - {item['title']}",
                f"- Owner: `{item['owner']}`",
                f"- Status: `{item['status']}`",
                f"- Evidence: {item['evidence']}",
                "",
            ]
        )
        for item in checklist_items
    )
    blockers = checklist_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Kickoff Checklist

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Delivery Sequence Summary: `{sequence_summary_path}`
- Risk Summary: `{risk_summary_path}`

## Kickoff Readiness
- kickoff_status: `{checklist_result.get("kickoff_status", "blocked")}`
- sequence_status: `{checklist_result.get("sequence_status", "blocked")}`
- register_status: `{checklist_result.get("register_status", "blocked")}`
- checklist_item_count: `{checklist_result.get("checklist_item_count", 0)}`
- passed_item_count: `{checklist_result.get("passed_item_count", 0)}`
- failed_item_count: `{checklist_result.get("failed_item_count", 0)}`
- high_risk_count: `{checklist_result.get("high_risk_count", 0)}`
- blocker_count: `{checklist_result.get("blocker_count", 0)}`

## Checklist Table
| Check ID | Title | Owner | Status | Evidence |
| --- | --- | --- | --- | --- |
{checklist_rows}

## Checklist Details
{checklist_details}

## Blockers
{blocker_lines}
"""


def generate_v1_1_kickoff_checklist(
    *,
    version_label: str,
    sequence_summary_json: Path,
    risk_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    sequence_summary_path = _resolve_path(sequence_summary_json)
    risk_summary_path = _resolve_path(risk_summary_json)
    sequence_summary = _load_json(sequence_summary_json)
    risk_summary = _load_json(risk_summary_json)

    checklist_items = build_kickoff_checklist(
        sequence_summary=sequence_summary,
        risk_summary=risk_summary,
    )
    checklist_result = evaluate_kickoff_status(
        sequence_summary=sequence_summary,
        risk_summary=risk_summary,
        checklist_items=checklist_items,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_kickoff_checklist_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        sequence_summary_path=sequence_summary_path,
        risk_summary_path=risk_summary_path,
        checklist_result=checklist_result,
        checklist_items=checklist_items,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "sequence_summary_path": str(sequence_summary_path),
        "risk_summary_path": str(risk_summary_path),
        **checklist_result,
        "checklist_items": checklist_items,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 kickoff checklist.")
    parser.add_argument("--version-label", default="v1.1", help="Kickoff checklist version label.")
    parser.add_argument(
        "--sequence-summary-json",
        default="dev_artifacts/roadmap/V1_1_delivery_sequence_stage10_step5_part4.summary.json",
        help="V1.1 delivery sequence summary json path.",
    )
    parser.add_argument(
        "--risk-summary-json",
        default="dev_artifacts/roadmap/V1_1_risk_register_stage10_step5_part3.summary.json",
        help="V1.1 risk register summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_kickoff_checklist_latest.md",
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
    target = generate_v1_1_kickoff_checklist(
        version_label=args.version_label.strip() or "v1.1",
        sequence_summary_json=Path(args.sequence_summary_json),
        risk_summary_json=Path(args.risk_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

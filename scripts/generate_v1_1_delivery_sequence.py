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


def build_delivery_phases(
    *,
    milestone_summary: dict[str, object],
    risk_summary: dict[str, object],
) -> list[dict[str, object]]:
    milestones_raw = milestone_summary.get("milestones", [])
    milestones = milestones_raw if isinstance(milestones_raw, list) else []
    by_id = {}
    for item in milestones:
        if not isinstance(item, dict):
            continue
        by_id[str(item.get("milestone_id", ""))] = item

    high_risk_count = int(risk_summary.get("high_risk_count", 0))
    phase_templates = [
        {
            "phase_id": "PHASE_1",
            "title": "Audio Source Routing Foundation",
            "milestone_id": "M1",
            "depends_on": [],
        },
        {
            "phase_id": "PHASE_2",
            "title": "Export Format Expansion",
            "milestone_id": "M2",
            "depends_on": ["PHASE_1"],
        },
        {
            "phase_id": "PHASE_3",
            "title": "Local ASR Enhancement",
            "milestone_id": "M3",
            "depends_on": ["PHASE_1"],
        },
    ]

    phases: list[dict[str, object]] = []
    for template in phase_templates:
        milestone = by_id.get(template["milestone_id"], {})
        item_count = int(milestone.get("item_count", 0)) if isinstance(milestone, dict) else 0
        item_ids = milestone.get("item_ids", []) if isinstance(milestone, dict) else []
        if not isinstance(item_ids, list):
            item_ids = []
        phase_gate = {
            "requires_previous_phases_passed": len(template["depends_on"]) > 0,
            "requires_high_risk_review": high_risk_count > 0,
        }
        phases.append(
            {
                "phase_id": template["phase_id"],
                "title": template["title"],
                "milestone_id": template["milestone_id"],
                "item_count": item_count,
                "item_ids": [str(x) for x in item_ids],
                "depends_on": template["depends_on"],
                "phase_gate": phase_gate,
            }
        )
    return phases


def evaluate_delivery_sequence(
    *,
    milestone_summary: dict[str, object],
    risk_summary: dict[str, object],
    phases: list[dict[str, object]],
) -> dict[str, object]:
    plan_status = str(milestone_summary.get("plan_status", "blocked"))
    register_status = str(risk_summary.get("register_status", "blocked"))
    phase_count = len(phases)
    non_empty_phase_count = sum(1 for item in phases if int(item.get("item_count", 0)) > 0)
    high_risk_count = int(risk_summary.get("high_risk_count", 0))

    blockers: list[str] = []
    if plan_status != "ready":
        blockers.append(f"plan_status is `{plan_status}`")
    if register_status != "ready":
        blockers.append(f"register_status is `{register_status}`")
    if phase_count == 0:
        blockers.append("delivery phase list is empty")
    if non_empty_phase_count == 0:
        blockers.append("no phase has planned items")

    sequence_status = "ready" if not blockers else "blocked"
    return {
        "sequence_status": sequence_status,
        "plan_status": plan_status,
        "register_status": register_status,
        "phase_count": phase_count,
        "non_empty_phase_count": non_empty_phase_count,
        "high_risk_count": high_risk_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_delivery_sequence_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    milestone_summary_path: Path,
    risk_summary_path: Path,
    sequence_result: dict[str, object],
    phases: list[dict[str, object]],
) -> str:
    phase_rows = "\n".join(
        f"| {item['phase_id']} | {item['title']} | {item['milestone_id']} | {item['item_count']} | {', '.join(item['depends_on']) if item['depends_on'] else '-'} |"
        for item in phases
    )
    detail_blocks = "\n".join(
        "\n".join(
            [
                f"### {item['phase_id']} - {item['title']}",
                f"- Milestone: `{item['milestone_id']}`",
                f"- Item Count: `{item['item_count']}`",
                f"- Item IDs: {', '.join(item['item_ids']) if item['item_ids'] else '-'}",
                f"- Depends On: {', '.join(item['depends_on']) if item['depends_on'] else '-'}",
                f"- Gate: requires_previous_phases_passed=`{item['phase_gate']['requires_previous_phases_passed']}`, requires_high_risk_review=`{item['phase_gate']['requires_high_risk_review']}`",
                "",
            ]
        )
        for item in phases
    )
    blockers = sequence_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Delivery Sequence

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Milestone Summary: `{milestone_summary_path}`
- Risk Summary: `{risk_summary_path}`

## Sequence Readiness
- sequence_status: `{sequence_result.get("sequence_status", "blocked")}`
- plan_status: `{sequence_result.get("plan_status", "blocked")}`
- register_status: `{sequence_result.get("register_status", "blocked")}`
- phase_count: `{sequence_result.get("phase_count", 0)}`
- non_empty_phase_count: `{sequence_result.get("non_empty_phase_count", 0)}`
- high_risk_count: `{sequence_result.get("high_risk_count", 0)}`
- blocker_count: `{sequence_result.get("blocker_count", 0)}`

## Phase Table
| Phase ID | Title | Milestone | Item Count | Depends On |
| --- | --- | --- | ---: | --- |
{phase_rows}

## Phase Details
{detail_blocks}

## Blockers
{blocker_lines}
"""


def generate_v1_1_delivery_sequence(
    *,
    version_label: str,
    milestone_summary_json: Path,
    risk_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    milestone_summary_path = _resolve_path(milestone_summary_json)
    risk_summary_path = _resolve_path(risk_summary_json)
    milestone_summary = _load_json(milestone_summary_json)
    risk_summary = _load_json(risk_summary_json)

    phases = build_delivery_phases(
        milestone_summary=milestone_summary,
        risk_summary=risk_summary,
    )
    sequence_result = evaluate_delivery_sequence(
        milestone_summary=milestone_summary,
        risk_summary=risk_summary,
        phases=phases,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_delivery_sequence_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        milestone_summary_path=milestone_summary_path,
        risk_summary_path=risk_summary_path,
        sequence_result=sequence_result,
        phases=phases,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "milestone_summary_path": str(milestone_summary_path),
        "risk_summary_path": str(risk_summary_path),
        **sequence_result,
        "phases": phases,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 delivery sequence.")
    parser.add_argument("--version-label", default="v1.1", help="Delivery sequence version label.")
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
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_delivery_sequence_latest.md",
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
    target = generate_v1_1_delivery_sequence(
        version_label=args.version_label.strip() or "v1.1",
        milestone_summary_json=Path(args.milestone_summary_json),
        risk_summary_json=Path(args.risk_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

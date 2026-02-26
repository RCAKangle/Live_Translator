from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MILESTONE_ORDER = ("M1", "M2", "M3")
MILESTONE_NAMES = {
    "M1": "Audio Source Routing Foundation",
    "M2": "Export Format Expansion",
    "M3": "Local ASR Enhancement",
}


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _load_json(path: Path) -> dict[str, object]:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"json file not found: {resolved}")
    return json.loads(resolved.read_text(encoding="utf-8-sig"))


def _assign_milestone(item_id: str) -> str:
    if "AUDIO_SOURCE_ROUTING" in item_id:
        return "M1"
    if "EXPORT_SRT_JSON" in item_id:
        return "M2"
    return "M3"


def build_milestones(backlog_items: list[dict[str, object]]) -> list[dict[str, object]]:
    grouped: dict[str, list[dict[str, object]]] = {key: [] for key in MILESTONE_ORDER}
    for item in backlog_items:
        item_id = str(item.get("item_id", ""))
        milestone = _assign_milestone(item_id)
        grouped[milestone].append(item)

    milestones: list[dict[str, object]] = []
    for milestone_id in MILESTONE_ORDER:
        items = grouped[milestone_id]
        milestones.append(
            {
                "milestone_id": milestone_id,
                "name": MILESTONE_NAMES[milestone_id],
                "target_sprint": milestone_id.replace("M", "Sprint "),
                "item_count": len(items),
                "item_ids": [str(item.get("item_id", "")) for item in items],
                "exit_criteria": [f"Complete {item.get('item_id', '')}" for item in items],
            }
        )
    return milestones


def evaluate_milestone_plan(backlog_summary: dict[str, object], milestones: list[dict[str, object]]) -> dict[str, object]:
    backlog_status = str(backlog_summary.get("backlog_status", "blocked"))
    total_item_count = int(backlog_summary.get("total_item_count", 0))
    planned_item_count = sum(int(item.get("item_count", 0)) for item in milestones)
    non_empty_milestones = sum(1 for item in milestones if int(item.get("item_count", 0)) > 0)

    blockers: list[str] = []
    if backlog_status != "ready":
        blockers.append(f"backlog_status is `{backlog_status}`")
    if total_item_count == 0:
        blockers.append("backlog total item count is 0")
    if planned_item_count != total_item_count:
        blockers.append(f"planned item count {planned_item_count} != backlog total {total_item_count}")
    if non_empty_milestones == 0:
        blockers.append("no milestone has planned items")

    plan_status = "ready" if not blockers else "blocked"
    return {
        "plan_status": plan_status,
        "backlog_status": backlog_status,
        "total_item_count": total_item_count,
        "planned_item_count": planned_item_count,
        "milestone_count": len(milestones),
        "non_empty_milestone_count": non_empty_milestones,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_milestone_plan_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    backlog_summary_path: Path,
    milestones: list[dict[str, object]],
    plan_result: dict[str, object],
) -> str:
    table_rows = "\n".join(
        f"| {item['milestone_id']} | {item['name']} | {item['target_sprint']} | {item['item_count']} | {', '.join(item['item_ids']) if item['item_ids'] else '-'} |"
        for item in milestones
    )
    detail_blocks: list[str] = []
    for item in milestones:
        exit_criteria = item.get("exit_criteria", [])
        if isinstance(exit_criteria, list) and exit_criteria:
            criteria_lines = [f"  - {line}" for line in exit_criteria]
        else:
            criteria_lines = ["  - None"]
        lines = [
            f"### {item['milestone_id']} - {item['name']}",
            f"- Target Sprint: `{item['target_sprint']}`",
            f"- Item Count: `{item['item_count']}`",
            "- Exit Criteria:",
            *criteria_lines,
            "",
        ]
        detail_blocks.append("\n".join(lines))
    detail_sections = "\n".join(detail_blocks)
    blockers = plan_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Milestone Plan

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Backlog Summary: `{backlog_summary_path}`

## Plan Readiness
- plan_status: `{plan_result.get("plan_status", "blocked")}`
- backlog_status: `{plan_result.get("backlog_status", "blocked")}`
- total_item_count: `{plan_result.get("total_item_count", 0)}`
- planned_item_count: `{plan_result.get("planned_item_count", 0)}`
- milestone_count: `{plan_result.get("milestone_count", 0)}`
- non_empty_milestone_count: `{plan_result.get("non_empty_milestone_count", 0)}`
- blocker_count: `{plan_result.get("blocker_count", 0)}`

## Milestone Table
| Milestone ID | Name | Target Sprint | Item Count | Item IDs |
| --- | --- | --- | ---: | --- |
{table_rows}

## Milestone Details
{detail_sections}

## Blockers
{blocker_lines}
"""


def generate_v1_1_milestone_plan(
    *,
    version_label: str,
    backlog_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    backlog_summary_path = _resolve_path(backlog_summary_json)
    backlog_summary = _load_json(backlog_summary_json)
    backlog_items_raw = backlog_summary.get("backlog_items", [])
    backlog_items = backlog_items_raw if isinstance(backlog_items_raw, list) else []

    milestones = build_milestones(backlog_items)
    plan_result = evaluate_milestone_plan(backlog_summary, milestones)
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_milestone_plan_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        backlog_summary_path=backlog_summary_path,
        milestones=milestones,
        plan_result=plan_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "backlog_summary_path": str(backlog_summary_path),
        **plan_result,
        "milestones": milestones,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 milestone plan from backlog.")
    parser.add_argument("--version-label", default="v1.1", help="Milestone plan version label.")
    parser.add_argument(
        "--backlog-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_backlog_stage10_step5_part1.summary.json",
        help="V1.1 backlog summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_milestone_plan_latest.md",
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
    target = generate_v1_1_milestone_plan(
        version_label=args.version_label.strip() or "v1.1",
        backlog_summary_json=Path(args.backlog_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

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


def build_execution_tracks(
    *,
    sequence_summary: dict[str, object],
) -> list[dict[str, object]]:
    phases_raw = sequence_summary.get("phases", [])
    phases = phases_raw if isinstance(phases_raw, list) else []

    tracks: list[dict[str, object]] = []
    for item in phases:
        if not isinstance(item, dict):
            continue
        phase_id = str(item.get("phase_id", "")).strip()
        if not phase_id:
            continue
        item_count = int(item.get("item_count", 0))
        tracks.append(
            {
                "track_id": phase_id,
                "title": str(item.get("title", "")),
                "milestone_id": str(item.get("milestone_id", "")),
                "item_count": item_count,
                "depends_on": [str(x) for x in (item.get("depends_on", []) if isinstance(item.get("depends_on", []), list) else [])],
                "track_status": "scheduled" if item_count > 0 else "empty",
            }
        )
    return tracks


def evaluate_execution_brief(
    *,
    kickoff_summary: dict[str, object],
    sequence_summary: dict[str, object],
    tracks: list[dict[str, object]],
) -> dict[str, object]:
    kickoff_status = str(kickoff_summary.get("kickoff_status", "blocked"))
    sequence_status = str(sequence_summary.get("sequence_status", "blocked"))
    checklist_item_count = int(kickoff_summary.get("checklist_item_count", 0))
    passed_item_count = int(kickoff_summary.get("passed_item_count", 0))

    total_planned_items = sum(int(item.get("item_count", 0)) for item in tracks)
    empty_track_count = sum(1 for item in tracks if str(item.get("track_status", "")) == "empty")

    blockers: list[str] = []
    if kickoff_status != "ready":
        blockers.append(f"kickoff_status is `{kickoff_status}`")
    if sequence_status != "ready":
        blockers.append(f"sequence_status is `{sequence_status}`")
    if not tracks:
        blockers.append("execution tracks are empty")
    if total_planned_items <= 0:
        blockers.append("total planned item count is 0")
    if passed_item_count < checklist_item_count:
        blockers.append(
            f"checklist not fully passed ({passed_item_count}/{checklist_item_count})"
        )

    start_decision = "go" if not blockers else "hold"
    return {
        "start_decision": start_decision,
        "kickoff_status": kickoff_status,
        "sequence_status": sequence_status,
        "track_count": len(tracks),
        "empty_track_count": empty_track_count,
        "total_planned_item_count": total_planned_items,
        "checklist_item_count": checklist_item_count,
        "passed_item_count": passed_item_count,
        "high_risk_count": int(kickoff_summary.get("high_risk_count", 0)),
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_execution_brief_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    kickoff_summary_path: Path,
    sequence_summary_path: Path,
    brief_result: dict[str, object],
    tracks: list[dict[str, object]],
) -> str:
    track_rows = "\n".join(
        f"| {item['track_id']} | {item['title']} | {item['milestone_id']} | {item['item_count']} | {item['track_status']} | {', '.join(item['depends_on']) if item['depends_on'] else '-'} |"
        for item in tracks
    )
    detail_blocks = "\n".join(
        "\n".join(
            [
                f"### {item['track_id']} - {item['title']}",
                f"- Milestone: `{item['milestone_id']}`",
                f"- Item Count: `{item['item_count']}`",
                f"- Track Status: `{item['track_status']}`",
                f"- Depends On: {', '.join(item['depends_on']) if item['depends_on'] else '-'}",
                "",
            ]
        )
        for item in tracks
    )
    blockers = brief_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Execution Brief

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Kickoff Summary: `{kickoff_summary_path}`
- Delivery Sequence Summary: `{sequence_summary_path}`

## Start Decision
- start_decision: `{brief_result.get("start_decision", "hold")}`
- kickoff_status: `{brief_result.get("kickoff_status", "blocked")}`
- sequence_status: `{brief_result.get("sequence_status", "blocked")}`
- track_count: `{brief_result.get("track_count", 0)}`
- empty_track_count: `{brief_result.get("empty_track_count", 0)}`
- total_planned_item_count: `{brief_result.get("total_planned_item_count", 0)}`
- checklist_item_count: `{brief_result.get("checklist_item_count", 0)}`
- passed_item_count: `{brief_result.get("passed_item_count", 0)}`
- high_risk_count: `{brief_result.get("high_risk_count", 0)}`
- blocker_count: `{brief_result.get("blocker_count", 0)}`

## Execution Track Table
| Track ID | Title | Milestone | Item Count | Track Status | Depends On |
| --- | --- | --- | ---: | --- | --- |
{track_rows}

## Execution Track Details
{detail_blocks}

## Blockers
{blocker_lines}
"""


def generate_v1_1_execution_brief(
    *,
    version_label: str,
    kickoff_summary_json: Path,
    sequence_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    kickoff_summary_path = _resolve_path(kickoff_summary_json)
    sequence_summary_path = _resolve_path(sequence_summary_json)
    kickoff_summary = _load_json(kickoff_summary_json)
    sequence_summary = _load_json(sequence_summary_json)

    tracks = build_execution_tracks(sequence_summary=sequence_summary)
    brief_result = evaluate_execution_brief(
        kickoff_summary=kickoff_summary,
        sequence_summary=sequence_summary,
        tracks=tracks,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_execution_brief_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        kickoff_summary_path=kickoff_summary_path,
        sequence_summary_path=sequence_summary_path,
        brief_result=brief_result,
        tracks=tracks,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "kickoff_summary_path": str(kickoff_summary_path),
        "sequence_summary_path": str(sequence_summary_path),
        **brief_result,
        "tracks": tracks,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 execution brief.")
    parser.add_argument("--version-label", default="v1.1", help="Execution brief version label.")
    parser.add_argument(
        "--kickoff-summary-json",
        default="dev_artifacts/roadmap/V1_1_kickoff_checklist_stage10_step5_part5.summary.json",
        help="V1.1 kickoff checklist summary json path.",
    )
    parser.add_argument(
        "--sequence-summary-json",
        default="dev_artifacts/roadmap/V1_1_delivery_sequence_stage10_step5_part4.summary.json",
        help="V1.1 delivery sequence summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_execution_brief_latest.md",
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
    target = generate_v1_1_execution_brief(
        version_label=args.version_label.strip() or "v1.1",
        kickoff_summary_json=Path(args.kickoff_summary_json),
        sequence_summary_json=Path(args.sequence_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

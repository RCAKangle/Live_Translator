from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MILESTONE_OWNER_MAP = {
    "M1": "audio",
    "M2": "export",
    "M3": "asr_local",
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


def build_owner_actions(
    *,
    execution_brief_summary: dict[str, object],
    risk_summary: dict[str, object],
) -> list[dict[str, object]]:
    actions: list[dict[str, object]] = []

    tracks_raw = execution_brief_summary.get("tracks", [])
    tracks = tracks_raw if isinstance(tracks_raw, list) else []
    for track in tracks:
        if not isinstance(track, dict):
            continue
        track_id = str(track.get("track_id", "")).strip()
        if not track_id:
            continue
        milestone_id = str(track.get("milestone_id", ""))
        owner = MILESTONE_OWNER_MAP.get(milestone_id, "runtime")
        item_count = int(track.get("item_count", 0))
        track_status = str(track.get("track_status", "empty"))
        action_status = "ready" if track_status == "scheduled" and item_count > 0 else "blocked"
        actions.append(
            {
                "action_id": f"ACTION_TRACK_{track_id}",
                "category": "delivery",
                "title": str(track.get("title", "")),
                "owner": owner,
                "status": action_status,
                "evidence": f"track_status={track_status}, item_count={item_count}",
                "depends_on": [str(x) for x in (track.get("depends_on", []) if isinstance(track.get("depends_on", []), list) else [])],
            }
        )

    risk_items_raw = risk_summary.get("risk_items", [])
    risk_items = risk_items_raw if isinstance(risk_items_raw, list) else []
    for risk in risk_items:
        if not isinstance(risk, dict):
            continue
        risk_id = str(risk.get("risk_id", "")).strip()
        if not risk_id:
            continue
        owner = str(risk.get("owner", "")).strip()
        mitigation = str(risk.get("mitigation", "")).strip()
        level = str(risk.get("level", "")).lower()
        if level not in {"high", "medium"}:
            continue
        action_status = "ready" if owner and mitigation else "blocked"
        actions.append(
            {
                "action_id": f"ACTION_RISK_{risk_id}",
                "category": "risk_mitigation",
                "title": str(risk.get("title", "")),
                "owner": owner or "unassigned",
                "status": action_status,
                "evidence": f"level={level}, mitigation_set={bool(mitigation)}",
                "depends_on": [],
            }
        )
    return actions


def evaluate_owner_action_matrix(
    *,
    execution_brief_summary: dict[str, object],
    risk_summary: dict[str, object],
    actions: list[dict[str, object]],
) -> dict[str, object]:
    start_decision = str(execution_brief_summary.get("start_decision", "hold"))
    register_status = str(risk_summary.get("register_status", "blocked"))

    total_action_count = len(actions)
    ready_action_count = sum(1 for item in actions if str(item.get("status", "")) == "ready")
    blocked_action_count = total_action_count - ready_action_count
    owners = {str(item.get("owner", "")).strip() for item in actions if str(item.get("owner", "")).strip()}
    owner_count = len(owners)

    blockers: list[str] = []
    if start_decision != "go":
        blockers.append(f"start_decision is `{start_decision}`")
    if register_status != "ready":
        blockers.append(f"register_status is `{register_status}`")
    if total_action_count == 0:
        blockers.append("action matrix is empty")
    if blocked_action_count > 0:
        blockers.append(f"blocked_action_count is {blocked_action_count}")
    if owner_count < 3:
        blockers.append(f"owner coverage too low: {owner_count}")

    matrix_status = "ready" if not blockers else "blocked"
    return {
        "matrix_status": matrix_status,
        "start_decision": start_decision,
        "register_status": register_status,
        "total_action_count": total_action_count,
        "ready_action_count": ready_action_count,
        "blocked_action_count": blocked_action_count,
        "owner_count": owner_count,
        "owners": sorted(owners),
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_owner_action_matrix_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    execution_brief_summary_path: Path,
    risk_summary_path: Path,
    matrix_result: dict[str, object],
    actions: list[dict[str, object]],
) -> str:
    action_rows = "\n".join(
        f"| {item['action_id']} | {item['category']} | {item['owner']} | {item['status']} | {item['title']} | {item['evidence']} |"
        for item in actions
    )
    detail_blocks = "\n".join(
        "\n".join(
            [
                f"### {item['action_id']} - {item['title']}",
                f"- Category: `{item['category']}`",
                f"- Owner: `{item['owner']}`",
                f"- Status: `{item['status']}`",
                f"- Depends On: {', '.join(item['depends_on']) if item['depends_on'] else '-'}",
                f"- Evidence: {item['evidence']}",
                "",
            ]
        )
        for item in actions
    )
    blockers = matrix_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    owner_lines = ", ".join(str(owner) for owner in matrix_result.get("owners", [])) or "-"
    return f"""# V1.1 Owner Action Matrix

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Execution Brief Summary: `{execution_brief_summary_path}`
- Risk Summary: `{risk_summary_path}`

## Matrix Readiness
- matrix_status: `{matrix_result.get("matrix_status", "blocked")}`
- start_decision: `{matrix_result.get("start_decision", "hold")}`
- register_status: `{matrix_result.get("register_status", "blocked")}`
- total_action_count: `{matrix_result.get("total_action_count", 0)}`
- ready_action_count: `{matrix_result.get("ready_action_count", 0)}`
- blocked_action_count: `{matrix_result.get("blocked_action_count", 0)}`
- owner_count: `{matrix_result.get("owner_count", 0)}`
- owners: {owner_lines}
- blocker_count: `{matrix_result.get("blocker_count", 0)}`

## Action Table
| Action ID | Category | Owner | Status | Title | Evidence |
| --- | --- | --- | --- | --- | --- |
{action_rows}

## Action Details
{detail_blocks}

## Blockers
{blocker_lines}
"""


def generate_v1_1_owner_action_matrix(
    *,
    version_label: str,
    execution_brief_summary_json: Path,
    risk_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    execution_brief_summary_path = _resolve_path(execution_brief_summary_json)
    risk_summary_path = _resolve_path(risk_summary_json)
    execution_brief_summary = _load_json(execution_brief_summary_json)
    risk_summary = _load_json(risk_summary_json)

    actions = build_owner_actions(
        execution_brief_summary=execution_brief_summary,
        risk_summary=risk_summary,
    )
    matrix_result = evaluate_owner_action_matrix(
        execution_brief_summary=execution_brief_summary,
        risk_summary=risk_summary,
        actions=actions,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_owner_action_matrix_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        execution_brief_summary_path=execution_brief_summary_path,
        risk_summary_path=risk_summary_path,
        matrix_result=matrix_result,
        actions=actions,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "execution_brief_summary_path": str(execution_brief_summary_path),
        "risk_summary_path": str(risk_summary_path),
        **matrix_result,
        "actions": actions,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 owner action matrix.")
    parser.add_argument("--version-label", default="v1.1", help="Owner action matrix version label.")
    parser.add_argument(
        "--execution-brief-summary-json",
        default="dev_artifacts/roadmap/V1_1_execution_brief_stage10_step5_part6.summary.json",
        help="V1.1 execution brief summary json path.",
    )
    parser.add_argument(
        "--risk-summary-json",
        default="dev_artifacts/roadmap/V1_1_risk_register_stage10_step5_part3.summary.json",
        help="V1.1 risk register summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_owner_action_matrix_latest.md",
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
    target = generate_v1_1_owner_action_matrix(
        version_label=args.version_label.strip() or "v1.1",
        execution_brief_summary_json=Path(args.execution_brief_summary_json),
        risk_summary_json=Path(args.risk_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

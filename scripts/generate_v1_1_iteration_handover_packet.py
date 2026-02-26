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


def build_handover_actions(
    *,
    execution_brief_summary: dict[str, object],
    owner_matrix_summary: dict[str, object],
) -> list[dict[str, object]]:
    actions: list[dict[str, object]] = []

    tracks_raw = execution_brief_summary.get("tracks", [])
    tracks = tracks_raw if isinstance(tracks_raw, list) else []
    for item in tracks:
        if not isinstance(item, dict):
            continue
        track_id = str(item.get("track_id", "")).strip()
        if not track_id:
            continue
        actions.append(
            {
                "action_id": f"HANDOVER_{track_id}",
                "title": str(item.get("title", "")),
                "owner_hint": str(item.get("milestone_id", "")),
                "item_count": int(item.get("item_count", 0)),
                "status": "ready" if int(item.get("item_count", 0)) > 0 else "blocked",
            }
        )

    matrix_actions_raw = owner_matrix_summary.get("actions", [])
    matrix_actions = matrix_actions_raw if isinstance(matrix_actions_raw, list) else []
    for item in matrix_actions:
        if not isinstance(item, dict):
            continue
        action_id = str(item.get("action_id", "")).strip()
        owner = str(item.get("owner", "")).strip()
        if not action_id:
            continue
        actions.append(
            {
                "action_id": f"HANDOVER_{action_id}",
                "title": str(item.get("title", "")),
                "owner_hint": owner or "unassigned",
                "item_count": 1,
                "status": "ready" if str(item.get("status", "")) == "ready" else "blocked",
            }
        )
    return actions


def evaluate_iteration_handover_packet(
    *,
    manifest_summary: dict[str, object],
    execution_brief_summary: dict[str, object],
    owner_matrix_summary: dict[str, object],
    actions: list[dict[str, object]],
) -> dict[str, object]:
    manifest_status = str(manifest_summary.get("manifest_status", "blocked"))
    start_decision = str(execution_brief_summary.get("start_decision", "hold"))
    matrix_status = str(owner_matrix_summary.get("matrix_status", "blocked"))

    total_action_count = len(actions)
    ready_action_count = sum(1 for item in actions if str(item.get("status", "")) == "ready")
    blocked_action_count = total_action_count - ready_action_count

    blockers: list[str] = []
    if manifest_status != "ready":
        blockers.append(f"manifest_status is `{manifest_status}`")
    if start_decision != "go":
        blockers.append(f"start_decision is `{start_decision}`")
    if matrix_status != "ready":
        blockers.append(f"matrix_status is `{matrix_status}`")
    if total_action_count == 0:
        blockers.append("handover action list is empty")
    if blocked_action_count > 0:
        blockers.append(f"blocked_action_count is {blocked_action_count}")

    handover_status = "ready" if not blockers else "blocked"
    return {
        "handover_status": handover_status,
        "manifest_status": manifest_status,
        "start_decision": start_decision,
        "matrix_status": matrix_status,
        "total_action_count": total_action_count,
        "ready_action_count": ready_action_count,
        "blocked_action_count": blocked_action_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_iteration_handover_packet_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    manifest_summary_path: Path,
    execution_brief_summary_path: Path,
    owner_matrix_summary_path: Path,
    handover_result: dict[str, object],
    actions: list[dict[str, object]],
) -> str:
    action_rows = "\n".join(
        f"| {item['action_id']} | {item['title']} | {item['owner_hint']} | {item['item_count']} | {item['status']} |"
        for item in actions
    )
    blockers = handover_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Iteration Handover Packet

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Manifest Summary: `{manifest_summary_path}`
- Execution Brief Summary: `{execution_brief_summary_path}`
- Owner Matrix Summary: `{owner_matrix_summary_path}`

## Handover Readiness
- handover_status: `{handover_result.get("handover_status", "blocked")}`
- manifest_status: `{handover_result.get("manifest_status", "blocked")}`
- start_decision: `{handover_result.get("start_decision", "hold")}`
- matrix_status: `{handover_result.get("matrix_status", "blocked")}`
- total_action_count: `{handover_result.get("total_action_count", 0)}`
- ready_action_count: `{handover_result.get("ready_action_count", 0)}`
- blocked_action_count: `{handover_result.get("blocked_action_count", 0)}`
- blocker_count: `{handover_result.get("blocker_count", 0)}`

## Action Handover Table
| Action ID | Title | Owner Hint | Item Count | Status |
| --- | --- | --- | ---: | --- |
{action_rows}

## Execution Commands
1. `powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part8.ps1"`
2. `powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part9.ps1"`

## Blockers
{blocker_lines}
"""


def generate_v1_1_iteration_handover_packet(
    *,
    version_label: str,
    manifest_summary_json: Path,
    execution_brief_summary_json: Path,
    owner_matrix_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    manifest_summary_path = _resolve_path(manifest_summary_json)
    execution_brief_summary_path = _resolve_path(execution_brief_summary_json)
    owner_matrix_summary_path = _resolve_path(owner_matrix_summary_json)

    manifest_summary = _load_json(manifest_summary_json)
    execution_brief_summary = _load_json(execution_brief_summary_json)
    owner_matrix_summary = _load_json(owner_matrix_summary_json)

    actions = build_handover_actions(
        execution_brief_summary=execution_brief_summary,
        owner_matrix_summary=owner_matrix_summary,
    )
    handover_result = evaluate_iteration_handover_packet(
        manifest_summary=manifest_summary,
        execution_brief_summary=execution_brief_summary,
        owner_matrix_summary=owner_matrix_summary,
        actions=actions,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_iteration_handover_packet_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        manifest_summary_path=manifest_summary_path,
        execution_brief_summary_path=execution_brief_summary_path,
        owner_matrix_summary_path=owner_matrix_summary_path,
        handover_result=handover_result,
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
        "manifest_summary_path": str(manifest_summary_path),
        "execution_brief_summary_path": str(execution_brief_summary_path),
        "owner_matrix_summary_path": str(owner_matrix_summary_path),
        **handover_result,
        "actions": actions,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 iteration handover packet.")
    parser.add_argument("--version-label", default="v1.1", help="Iteration handover version label.")
    parser.add_argument(
        "--manifest-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_manifest_stage10_step5_part8.summary.json",
        help="V1.1 iteration manifest summary json path.",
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
        default="dev_artifacts/roadmap/V1_1_iteration_handover_packet_latest.md",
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
    target = generate_v1_1_iteration_handover_packet(
        version_label=args.version_label.strip() or "v1.1",
        manifest_summary_json=Path(args.manifest_summary_json),
        execution_brief_summary_json=Path(args.execution_brief_summary_json),
        owner_matrix_summary_json=Path(args.owner_matrix_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

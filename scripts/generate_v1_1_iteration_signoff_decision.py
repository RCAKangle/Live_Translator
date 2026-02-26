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


def build_signoff_checks(
    *,
    manifest_summary: dict[str, object],
    handover_summary: dict[str, object],
    owner_matrix_summary: dict[str, object],
) -> list[dict[str, object]]:
    checks = [
        {
            "check_id": "SIGNOFF_MANIFEST_READY",
            "title": "迭代执行包 Manifest 就绪",
            "status": "pass" if str(manifest_summary.get("manifest_status", "blocked")) == "ready" else "blocked",
            "evidence": f"manifest_status={manifest_summary.get('manifest_status', 'blocked')}",
        },
        {
            "check_id": "SIGNOFF_HANDOVER_READY",
            "title": "迭代交接包就绪",
            "status": "pass" if str(handover_summary.get("handover_status", "blocked")) == "ready" else "blocked",
            "evidence": f"handover_status={handover_summary.get('handover_status', 'blocked')}",
        },
        {
            "check_id": "SIGNOFF_EXECUTION_GO",
            "title": "执行决策为 GO",
            "status": "pass" if str(handover_summary.get("start_decision", "hold")) == "go" else "blocked",
            "evidence": f"start_decision={handover_summary.get('start_decision', 'hold')}",
        },
        {
            "check_id": "SIGNOFF_OWNER_MATRIX_READY",
            "title": "负责人行动矩阵就绪",
            "status": "pass" if str(owner_matrix_summary.get("matrix_status", "blocked")) == "ready" else "blocked",
            "evidence": f"matrix_status={owner_matrix_summary.get('matrix_status', 'blocked')}",
        },
        {
            "check_id": "SIGNOFF_NO_BLOCKED_ACTIONS",
            "title": "无阻断行动项",
            "status": "pass" if int(handover_summary.get("blocked_action_count", 1)) == 0 else "blocked",
            "evidence": f"blocked_action_count={handover_summary.get('blocked_action_count', 1)}",
        },
    ]
    return checks


def evaluate_iteration_signoff(
    *,
    checks: list[dict[str, object]],
    manifest_summary: dict[str, object],
    handover_summary: dict[str, object],
) -> dict[str, object]:
    blocked_checks = [item for item in checks if str(item.get("status", "")) != "pass"]
    blockers = [f"{item.get('check_id')} blocked: {item.get('evidence')}" for item in blocked_checks]
    signoff_status = "pass" if not blockers else "blocked"
    approval_scope = "v1.1_iteration_execution" if signoff_status == "pass" else "none"
    return {
        "signoff_status": signoff_status,
        "approval_scope": approval_scope,
        "manifest_status": str(manifest_summary.get("manifest_status", "blocked")),
        "handover_status": str(handover_summary.get("handover_status", "blocked")),
        "start_decision": str(handover_summary.get("start_decision", "hold")),
        "check_count": len(checks),
        "passed_check_count": len(checks) - len(blocked_checks),
        "blocked_check_count": len(blocked_checks),
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_iteration_signoff_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    manifest_summary_path: Path,
    handover_summary_path: Path,
    owner_matrix_summary_path: Path,
    signoff_result: dict[str, object],
    checks: list[dict[str, object]],
) -> str:
    check_rows = "\n".join(
        f"| {item['check_id']} | {item['title']} | {item['status']} | {item['evidence']} |"
        for item in checks
    )
    blockers = signoff_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Iteration Signoff Decision

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Manifest Summary: `{manifest_summary_path}`
- Handover Summary: `{handover_summary_path}`
- Owner Matrix Summary: `{owner_matrix_summary_path}`

## Decision
- signoff_status: `{signoff_result.get("signoff_status", "blocked")}`
- approval_scope: `{signoff_result.get("approval_scope", "none")}`
- manifest_status: `{signoff_result.get("manifest_status", "blocked")}`
- handover_status: `{signoff_result.get("handover_status", "blocked")}`
- start_decision: `{signoff_result.get("start_decision", "hold")}`
- check_count: `{signoff_result.get("check_count", 0)}`
- passed_check_count: `{signoff_result.get("passed_check_count", 0)}`
- blocked_check_count: `{signoff_result.get("blocked_check_count", 0)}`
- blocker_count: `{signoff_result.get("blocker_count", 0)}`

## Check Table
| Check ID | Title | Status | Evidence |
| --- | --- | --- | --- |
{check_rows}

## Blockers
{blocker_lines}
"""


def generate_v1_1_iteration_signoff_decision(
    *,
    version_label: str,
    manifest_summary_json: Path,
    handover_summary_json: Path,
    owner_matrix_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    manifest_summary_path = _resolve_path(manifest_summary_json)
    handover_summary_path = _resolve_path(handover_summary_json)
    owner_matrix_summary_path = _resolve_path(owner_matrix_summary_json)

    manifest_summary = _load_json(manifest_summary_json)
    handover_summary = _load_json(handover_summary_json)
    owner_matrix_summary = _load_json(owner_matrix_summary_json)

    checks = build_signoff_checks(
        manifest_summary=manifest_summary,
        handover_summary=handover_summary,
        owner_matrix_summary=owner_matrix_summary,
    )
    signoff_result = evaluate_iteration_signoff(
        checks=checks,
        manifest_summary=manifest_summary,
        handover_summary=handover_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_iteration_signoff_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        manifest_summary_path=manifest_summary_path,
        handover_summary_path=handover_summary_path,
        owner_matrix_summary_path=owner_matrix_summary_path,
        signoff_result=signoff_result,
        checks=checks,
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
        "handover_summary_path": str(handover_summary_path),
        "owner_matrix_summary_path": str(owner_matrix_summary_path),
        **signoff_result,
        "checks": checks,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 iteration signoff decision.")
    parser.add_argument("--version-label", default="v1.1", help="Iteration signoff version label.")
    parser.add_argument(
        "--manifest-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_manifest_stage10_step5_part8.summary.json",
        help="V1.1 iteration manifest summary json path.",
    )
    parser.add_argument(
        "--handover-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_handover_packet_stage10_step5_part9.summary.json",
        help="V1.1 iteration handover summary json path.",
    )
    parser.add_argument(
        "--owner-matrix-summary-json",
        default="dev_artifacts/roadmap/V1_1_owner_action_matrix_stage10_step5_part7.summary.json",
        help="V1.1 owner action matrix summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_iteration_signoff_decision_latest.md",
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
    target = generate_v1_1_iteration_signoff_decision(
        version_label=args.version_label.strip() or "v1.1",
        manifest_summary_json=Path(args.manifest_summary_json),
        handover_summary_json=Path(args.handover_summary_json),
        owner_matrix_summary_json=Path(args.owner_matrix_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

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


def _build_default_backlog_items() -> list[dict[str, object]]:
    return [
        {
            "item_id": "V1_1_AUDIO_SOURCE_ROUTING",
            "title": "应用级音源选择与路由",
            "priority": "P0",
            "effort": "L",
            "status": "proposed",
            "target_version": "v1.1",
            "rationale": "满足多场景下按应用选择捕捉音源，减少系统全局噪音干扰。",
            "acceptance_criteria": [
                "可在 UI 选择系统全局或指定应用音源。",
                "音源切换后实时链路不断流并可恢复。",
                "错误提示可区分权限、设备不可用与目标应用不存在。",
            ],
        },
        {
            "item_id": "V1_1_EXPORT_SRT_JSON",
            "title": "新增 SRT/JSON 导出格式",
            "priority": "P0",
            "effort": "M",
            "status": "proposed",
            "target_version": "v1.1",
            "rationale": "满足字幕后处理和结构化数据分析场景。",
            "acceptance_criteria": [
                "支持 SRT 与 JSON 两种导出格式。",
                "导出内容包含时间戳、原文、译文与会话标识。",
                "导出失败时提供可读错误信息并记录日志。",
            ],
        },
        {
            "item_id": "V1_1_LOCAL_ASR_ENHANCEMENT",
            "title": "本地 ASR 质量与可用性增强",
            "priority": "P1",
            "effort": "L",
            "status": "proposed",
            "target_version": "v1.1",
            "rationale": "降低本地模式门槛，提升离线可用性与识别质量稳定性。",
            "acceptance_criteria": [
                "引导页可检测并提示模型状态与推荐配置。",
                "本地模式在缺模型时提供一键拉取/指引流程。",
                "本地模式在 live/video/meeting 场景达到约定质量阈值。",
            ],
        },
    ]


def evaluate_backlog_status(
    *,
    handover_summary: dict[str, object],
    acceptance_summary: dict[str, object],
    backlog_items: list[dict[str, object]],
) -> dict[str, object]:
    handover_status = str(handover_summary.get("handover_status", "blocked"))
    ready_for_distribution = bool(handover_summary.get("ready_for_distribution", False))
    acceptance_status = str(acceptance_summary.get("acceptance_status", "blocked"))

    blockers: list[str] = []
    if handover_status != "pass":
        blockers.append(f"handover_status is `{handover_status}`")
    if not ready_for_distribution:
        blockers.append("ready_for_distribution is false")
    if acceptance_status != "pass":
        blockers.append(f"acceptance_status is `{acceptance_status}`")
    if not backlog_items:
        blockers.append("backlog item list is empty")

    counts_by_priority: dict[str, int] = {}
    for item in backlog_items:
        priority = str(item.get("priority", "P2"))
        counts_by_priority[priority] = counts_by_priority.get(priority, 0) + 1

    backlog_status = "ready" if not blockers else "blocked"
    return {
        "backlog_status": backlog_status,
        "handover_status": handover_status,
        "ready_for_distribution": ready_for_distribution,
        "acceptance_status": acceptance_status,
        "total_item_count": len(backlog_items),
        "counts_by_priority": counts_by_priority,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_backlog_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    handover_summary_path: Path,
    acceptance_summary_path: Path,
    backlog_items: list[dict[str, object]],
    backlog_result: dict[str, object],
) -> str:
    table_rows = "\n".join(
        f"| {item['item_id']} | {item['title']} | {item['priority']} | {item['effort']} | {item['status']} | {item['target_version']} |"
        for item in backlog_items
    )
    details = "\n".join(
        "\n".join(
            [
                f"### {item['item_id']} - {item['title']}",
                f"- Priority: `{item['priority']}`",
                f"- Effort: `{item['effort']}`",
                f"- Rationale: {item['rationale']}",
                "- Acceptance Criteria:",
                *[f"  - {line}" for line in item.get("acceptance_criteria", [])],
                "",
            ]
        )
        for item in backlog_items
    )
    blockers = backlog_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)

    return f"""# V1.1 Iteration Backlog

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Handover Summary: `{handover_summary_path}`
- Acceptance Summary: `{acceptance_summary_path}`

## Backlog Readiness
- backlog_status: `{backlog_result.get("backlog_status", "blocked")}`
- handover_status: `{backlog_result.get("handover_status", "blocked")}`
- ready_for_distribution: `{backlog_result.get("ready_for_distribution", False)}`
- acceptance_status: `{backlog_result.get("acceptance_status", "blocked")}`
- total_item_count: `{backlog_result.get("total_item_count", 0)}`
- blocker_count: `{backlog_result.get("blocker_count", 0)}`

## Backlog Table
| Item ID | Title | Priority | Effort | Status | Target Version |
| --- | --- | --- | --- | --- | --- |
{table_rows}

## Item Details
{details}

## Blockers
{blocker_lines}
"""


def generate_v1_1_iteration_backlog(
    *,
    version_label: str,
    handover_summary_json: Path,
    acceptance_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    handover_summary_path = _resolve_path(handover_summary_json)
    acceptance_summary_path = _resolve_path(acceptance_summary_json)
    handover_summary = _load_json(handover_summary_json)
    acceptance_summary = _load_json(acceptance_summary_json)

    backlog_items = _build_default_backlog_items()
    backlog_result = evaluate_backlog_status(
        handover_summary=handover_summary,
        acceptance_summary=acceptance_summary,
        backlog_items=backlog_items,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_backlog_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        handover_summary_path=handover_summary_path,
        acceptance_summary_path=acceptance_summary_path,
        backlog_items=backlog_items,
        backlog_result=backlog_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "handover_summary_path": str(handover_summary_path),
        "acceptance_summary_path": str(acceptance_summary_path),
        **backlog_result,
        "backlog_items": backlog_items,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 iteration backlog.")
    parser.add_argument("--version-label", default="v1.1", help="Iteration backlog version label.")
    parser.add_argument(
        "--handover-summary-json",
        default="dev_artifacts/releases/release_index/V1_release_handover_packet_stage10_step4_part4.summary.json",
        help="Release handover summary json path.",
    )
    parser.add_argument(
        "--acceptance-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_report_stage10_step3_part1.summary.json",
        help="Acceptance report summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_iteration_backlog_latest.md",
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
    target = generate_v1_1_iteration_backlog(
        version_label=args.version_label.strip() or "v1.1",
        handover_summary_json=Path(args.handover_summary_json),
        acceptance_summary_json=Path(args.acceptance_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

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


def _build_default_risks() -> list[dict[str, object]]:
    return [
        {
            "risk_id": "RISK_AUDIO_SOURCE_ROUTING_COMPLEXITY",
            "title": "应用级音源路由复杂度导致跨设备行为不一致",
            "level": "high",
            "owner": "audio",
            "status": "open",
            "trigger": "不同声卡/驱动环境下路由策略差异",
            "mitigation": "建立设备兼容矩阵与回退策略，优先覆盖主流 WASAPI 设备。",
        },
        {
            "risk_id": "RISK_EXPORT_FORMAT_COMPATIBILITY",
            "title": "SRT/JSON 导出在边界时间戳上出现兼容性问题",
            "level": "medium",
            "owner": "export",
            "status": "open",
            "trigger": "长会话或分片抖动导致时间戳精度偏差",
            "mitigation": "统一时间戳归一化与导出 schema 校验，补充回归样本。",
        },
        {
            "risk_id": "RISK_LOCAL_ASR_QUALITY_VARIANCE",
            "title": "本地 ASR 在真实场景中的质量波动超出阈值",
            "level": "high",
            "owner": "asr_local",
            "status": "open",
            "trigger": "模型版本差异与硬件算力不足",
            "mitigation": "引入质量基线评测脚本与模型推荐策略，提供降级提示。",
        },
        {
            "risk_id": "RISK_REALTIME_REGRESSION",
            "title": "新增功能引入实时链路回归",
            "level": "medium",
            "owner": "runtime",
            "status": "open",
            "trigger": "新增路径影响转录/翻译主循环时延",
            "mitigation": "阶段性运行 real-chain 脚本并设置门禁阈值。",
        },
    ]


def evaluate_risk_register(
    *,
    backlog_summary: dict[str, object],
    milestone_summary: dict[str, object],
    risk_items: list[dict[str, object]],
) -> dict[str, object]:
    backlog_status = str(backlog_summary.get("backlog_status", "blocked"))
    plan_status = str(milestone_summary.get("plan_status", "blocked"))
    total_risk_count = len(risk_items)
    high_risk_count = sum(1 for item in risk_items if str(item.get("level", "")).lower() == "high")
    mitigation_missing_count = sum(1 for item in risk_items if not str(item.get("mitigation", "")).strip())
    owner_missing_count = sum(1 for item in risk_items if not str(item.get("owner", "")).strip())

    blockers: list[str] = []
    if backlog_status != "ready":
        blockers.append(f"backlog_status is `{backlog_status}`")
    if plan_status != "ready":
        blockers.append(f"plan_status is `{plan_status}`")
    if total_risk_count == 0:
        blockers.append("risk item list is empty")
    if mitigation_missing_count > 0:
        blockers.append(f"mitigation_missing_count is {mitigation_missing_count}")
    if owner_missing_count > 0:
        blockers.append(f"owner_missing_count is {owner_missing_count}")

    register_status = "ready" if not blockers else "blocked"
    return {
        "register_status": register_status,
        "backlog_status": backlog_status,
        "plan_status": plan_status,
        "total_risk_count": total_risk_count,
        "high_risk_count": high_risk_count,
        "mitigation_missing_count": mitigation_missing_count,
        "owner_missing_count": owner_missing_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_risk_register_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    backlog_summary_path: Path,
    milestone_summary_path: Path,
    risk_items: list[dict[str, object]],
    register_result: dict[str, object],
) -> str:
    risk_rows = "\n".join(
        f"| {item['risk_id']} | {item['level']} | {item['owner']} | {item['status']} | {item['title']} |"
        for item in risk_items
    )
    detail_blocks = "\n".join(
        "\n".join(
            [
                f"### {item['risk_id']}",
                f"- Title: {item['title']}",
                f"- Level: `{item['level']}`",
                f"- Owner: `{item['owner']}`",
                f"- Trigger: {item['trigger']}",
                f"- Mitigation: {item['mitigation']}",
                "",
            ]
        )
        for item in risk_items
    )
    blockers = register_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Risk Register

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Backlog Summary: `{backlog_summary_path}`
- Milestone Summary: `{milestone_summary_path}`

## Register Readiness
- register_status: `{register_result.get("register_status", "blocked")}`
- backlog_status: `{register_result.get("backlog_status", "blocked")}`
- plan_status: `{register_result.get("plan_status", "blocked")}`
- total_risk_count: `{register_result.get("total_risk_count", 0)}`
- high_risk_count: `{register_result.get("high_risk_count", 0)}`
- mitigation_missing_count: `{register_result.get("mitigation_missing_count", 0)}`
- owner_missing_count: `{register_result.get("owner_missing_count", 0)}`
- blocker_count: `{register_result.get("blocker_count", 0)}`

## Risk Table
| Risk ID | Level | Owner | Status | Title |
| --- | --- | --- | --- | --- |
{risk_rows}

## Risk Details
{detail_blocks}

## Blockers
{blocker_lines}
"""


def generate_v1_1_risk_register(
    *,
    version_label: str,
    backlog_summary_json: Path,
    milestone_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    backlog_summary_path = _resolve_path(backlog_summary_json)
    milestone_summary_path = _resolve_path(milestone_summary_json)
    backlog_summary = _load_json(backlog_summary_json)
    milestone_summary = _load_json(milestone_summary_json)

    risk_items = _build_default_risks()
    register_result = evaluate_risk_register(
        backlog_summary=backlog_summary,
        milestone_summary=milestone_summary,
        risk_items=risk_items,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_risk_register_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        backlog_summary_path=backlog_summary_path,
        milestone_summary_path=milestone_summary_path,
        risk_items=risk_items,
        register_result=register_result,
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
        "milestone_summary_path": str(milestone_summary_path),
        **register_result,
        "risk_items": risk_items,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 risk register.")
    parser.add_argument("--version-label", default="v1.1", help="Risk register version label.")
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
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_risk_register_latest.md",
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
    target = generate_v1_1_risk_register(
        version_label=args.version_label.strip() or "v1.1",
        backlog_summary_json=Path(args.backlog_summary_json),
        milestone_summary_json=Path(args.milestone_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

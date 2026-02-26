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
    return json.loads(resolved.read_text(encoding="utf-8"))


def evaluate_blocker_gate(
    *,
    checklist_summary: dict[str, object],
    coverage_summary: dict[str, object],
) -> dict[str, object]:
    expected_total = int(checklist_summary.get("total_item_count", 0))
    coverage_total = int(coverage_summary.get("total_item_count", 0))
    missing_evidence_count = int(coverage_summary.get("missing_evidence_count", 0))
    ready_item_count = int(coverage_summary.get("ready_item_count", 0))

    blocker_reasons: list[str] = []
    if expected_total != coverage_total:
        blocker_reasons.append(
            f"Checklist item count mismatch: checklist={expected_total}, coverage={coverage_total}."
        )
    if missing_evidence_count > 0:
        blocker_reasons.append(
            f"Coverage has {missing_evidence_count} item(s) without complete evidence."
        )

    rows = coverage_summary.get("rows", [])
    blocker_items: list[dict[str, object]] = []
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict):
                continue
            if str(row.get("status", "")) != "ready":
                blocker_items.append(
                    {
                        "item_id": str(row.get("item_id", "")),
                        "item": str(row.get("item", "")),
                        "status": str(row.get("status", "")),
                    }
                )

    gate_status = "pass" if not blocker_reasons else "blocked"
    return {
        "gate_status": gate_status,
        "expected_total_item_count": expected_total,
        "coverage_total_item_count": coverage_total,
        "ready_item_count": ready_item_count,
        "missing_evidence_count": missing_evidence_count,
        "blocker_count": len(blocker_items) if missing_evidence_count > 0 else len(blocker_reasons),
        "blocker_reasons": blocker_reasons,
        "blocker_items": blocker_items,
    }


def build_blocker_gate_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    checklist_summary_path: Path,
    coverage_summary_path: Path,
    gate_result: dict[str, object],
) -> str:
    blocker_reasons = gate_result.get("blocker_reasons", [])
    blocker_items = gate_result.get("blocker_items", [])

    reasons_section = "- None" if not blocker_reasons else "\n".join(
        f"- {reason}" for reason in blocker_reasons
    )
    if isinstance(blocker_items, list) and blocker_items:
        items_section = "\n".join(
            f"- `{item.get('item_id', '')}` | {item.get('status', '')} | {item.get('item', '')}"
            for item in blocker_items
            if isinstance(item, dict)
        )
    else:
        items_section = "- None"

    return f"""# V1 Acceptance Blocker Gate Report

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Checklist Summary: `{checklist_summary_path}`
- Coverage Summary: `{coverage_summary_path}`

## Gate Result
- gate_status: `{gate_result.get("gate_status", "blocked")}`
- expected_total_item_count: `{gate_result.get("expected_total_item_count", 0)}`
- coverage_total_item_count: `{gate_result.get("coverage_total_item_count", 0)}`
- ready_item_count: `{gate_result.get("ready_item_count", 0)}`
- missing_evidence_count: `{gate_result.get("missing_evidence_count", 0)}`
- blocker_count: `{gate_result.get("blocker_count", 0)}`

## Blocker Reasons
{reasons_section}

## Blocker Items
{items_section}
"""


def generate_blocker_gate_report(
    *,
    version_label: str,
    checklist_summary_json: Path,
    coverage_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    checklist_summary_path = _resolve_path(checklist_summary_json)
    coverage_summary_path = _resolve_path(coverage_summary_json)
    checklist_summary = _load_json(checklist_summary_json)
    coverage_summary = _load_json(coverage_summary_json)

    gate_result = evaluate_blocker_gate(
        checklist_summary=checklist_summary,
        coverage_summary=coverage_summary,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    markdown = build_blocker_gate_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        checklist_summary_path=checklist_summary_path,
        coverage_summary_path=coverage_summary_path,
        gate_result=gate_result,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "checklist_summary_path": str(checklist_summary_path),
        "coverage_summary_path": str(coverage_summary_path),
        **gate_result,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance blocker gate report.")
    parser.add_argument("--version-label", default="v1", help="Gate report version label.")
    parser.add_argument(
        "--checklist-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part1.summary.json",
        help="Checklist summary json path.",
    )
    parser.add_argument(
        "--coverage-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part2.summary.json",
        help="Coverage summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_blocker_gate_latest.md",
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
    target = generate_blocker_gate_report(
        version_label=args.version_label.strip() or "v1",
        checklist_summary_json=Path(args.checklist_summary_json),
        coverage_summary_json=Path(args.coverage_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PART_PATTERN = re.compile(r"^stage10_step5_part(\d+)$")


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _load_json(path: Path) -> dict[str, object]:
    resolved = _resolve_path(path)
    if not resolved.exists():
        raise FileNotFoundError(f"json file not found: {resolved}")
    return json.loads(resolved.read_text(encoding="utf-8-sig"))


def collect_step5_result_dirs(*, results_root: Path, expected_part_count: int) -> dict[str, object]:
    root = _resolve_path(results_root)
    part_numbers: list[int] = []
    dir_names: list[str] = []
    if root.exists():
        for item in root.iterdir():
            if not item.is_dir():
                continue
            match = PART_PATTERN.match(item.name)
            if not match:
                continue
            part_no = int(match.group(1))
            part_numbers.append(part_no)
            dir_names.append(item.name)
    part_numbers = sorted(set(part_numbers))
    dir_names = sorted(dir_names)
    expected = list(range(1, expected_part_count + 1))
    missing = [part for part in expected if part not in part_numbers]
    return {
        "result_root": str(root),
        "found_part_numbers": part_numbers,
        "found_result_dirs": dir_names,
        "expected_part_numbers": expected,
        "missing_part_numbers": missing,
    }


def evaluate_step5_closure(
    *,
    signoff_summary: dict[str, object],
    cleanup_summary: dict[str, object],
    result_inventory: dict[str, object],
    expected_part_count: int,
) -> dict[str, object]:
    signoff_status = str(signoff_summary.get("signoff_status", "blocked"))
    cleanup_status = str(cleanup_summary.get("cleanup_status", "blocked"))

    found_part_numbers_raw = result_inventory.get("found_part_numbers", [])
    found_part_numbers = found_part_numbers_raw if isinstance(found_part_numbers_raw, list) else []
    missing_part_numbers_raw = result_inventory.get("missing_part_numbers", [])
    missing_part_numbers = missing_part_numbers_raw if isinstance(missing_part_numbers_raw, list) else []

    completed_part_count = len(found_part_numbers)
    missing_part_count = len(missing_part_numbers)

    blockers: list[str] = []
    if signoff_status != "pass":
        blockers.append(f"signoff_status is `{signoff_status}`")
    if cleanup_status != "ready":
        blockers.append(f"cleanup_status is `{cleanup_status}`")
    if completed_part_count < expected_part_count:
        blockers.append(f"completed_part_count is {completed_part_count}, expected {expected_part_count}")
    if missing_part_count > 0:
        blockers.append(f"missing_part_numbers={missing_part_numbers}")

    closure_status = "ready" if not blockers else "blocked"
    stage5_status_recommendation = "completed" if closure_status == "ready" else "in_progress"
    return {
        "closure_status": closure_status,
        "stage5_status_recommendation": stage5_status_recommendation,
        "signoff_status": signoff_status,
        "cleanup_status": cleanup_status,
        "expected_part_count": expected_part_count,
        "completed_part_count": completed_part_count,
        "missing_part_count": missing_part_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_step5_closure_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    signoff_summary_path: Path,
    cleanup_summary_path: Path,
    closure_result: dict[str, object],
    result_inventory: dict[str, object],
) -> str:
    found_dirs = result_inventory.get("found_result_dirs", [])
    found_lines = (
        "\n".join(f"- `{item}`" for item in found_dirs if isinstance(item, str))
        if isinstance(found_dirs, list) and found_dirs
        else "- None"
    )
    missing_parts = result_inventory.get("missing_part_numbers", [])
    missing_lines = (
        "\n".join(f"- part{int(item)}" for item in missing_parts if isinstance(item, int))
        if isinstance(missing_parts, list) and missing_parts
        else "- None"
    )
    blockers = closure_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Step5 Closure Report

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Signoff Summary: `{signoff_summary_path}`
- Cleanup Summary: `{cleanup_summary_path}`
- Results Root: `{result_inventory.get("result_root", "")}`

## Closure Decision
- closure_status: `{closure_result.get("closure_status", "blocked")}`
- stage5_status_recommendation: `{closure_result.get("stage5_status_recommendation", "in_progress")}`
- signoff_status: `{closure_result.get("signoff_status", "blocked")}`
- cleanup_status: `{closure_result.get("cleanup_status", "blocked")}`
- expected_part_count: `{closure_result.get("expected_part_count", 0)}`
- completed_part_count: `{closure_result.get("completed_part_count", 0)}`
- missing_part_count: `{closure_result.get("missing_part_count", 0)}`
- blocker_count: `{closure_result.get("blocker_count", 0)}`

## Found Result Dirs
{found_lines}

## Missing Parts
{missing_lines}

## Blockers
{blocker_lines}
"""


def generate_v1_1_step5_closure_report(
    *,
    version_label: str,
    signoff_summary_json: Path,
    cleanup_summary_json: Path,
    output_file: Path,
    expected_part_count: int = 11,
    results_root: Path | None = None,
    summary_json_file: Path | None = None,
) -> Path:
    signoff_summary_path = _resolve_path(signoff_summary_json)
    cleanup_summary_path = _resolve_path(cleanup_summary_json)
    signoff_summary = _load_json(signoff_summary_json)
    cleanup_summary = _load_json(cleanup_summary_json)

    result_inventory = collect_step5_result_dirs(
        results_root=results_root or Path("dev_artifacts/manual_tests/results"),
        expected_part_count=expected_part_count,
    )
    closure_result = evaluate_step5_closure(
        signoff_summary=signoff_summary,
        cleanup_summary=cleanup_summary,
        result_inventory=result_inventory,
        expected_part_count=expected_part_count,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_step5_closure_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        signoff_summary_path=signoff_summary_path,
        cleanup_summary_path=cleanup_summary_path,
        closure_result=closure_result,
        result_inventory=result_inventory,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "signoff_summary_path": str(signoff_summary_path),
        "cleanup_summary_path": str(cleanup_summary_path),
        **closure_result,
        **result_inventory,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 step5 closure report.")
    parser.add_argument("--version-label", default="v1.1", help="Step5 closure version label.")
    parser.add_argument(
        "--signoff-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_signoff_decision_stage10_step5_part10.summary.json",
        help="V1.1 signoff summary json path.",
    )
    parser.add_argument(
        "--cleanup-summary-json",
        default="dev_artifacts/roadmap/V1_1_cleanup_inventory_stage10_step5_part11.summary.json",
        help="V1.1 cleanup inventory summary json path.",
    )
    parser.add_argument(
        "--expected-part-count",
        type=int,
        default=11,
        help="Expected completed part count before closure.",
    )
    parser.add_argument(
        "--results-root",
        default="dev_artifacts/manual_tests/results",
        help="Manual result root for stage10 step5 part directories.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_step5_closure_report_latest.md",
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
    target = generate_v1_1_step5_closure_report(
        version_label=args.version_label.strip() or "v1.1",
        signoff_summary_json=Path(args.signoff_summary_json),
        cleanup_summary_json=Path(args.cleanup_summary_json),
        output_file=Path(args.output_file),
        expected_part_count=max(1, int(args.expected_part_count)),
        results_root=Path(args.results_root),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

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


def _display_path(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def collect_cleanup_inventory(*, project_root: Path) -> dict[str, list[str]]:
    cache_targets: list[str] = []
    for candidate in [
        project_root / "dev_artifacts" / "cache" / "pycache",
        project_root / "tests" / ".tmp",
    ]:
        if candidate.exists():
            cache_targets.append(_display_path(candidate, project_root))

    manual_scripts = sorted(
        _display_path(path, project_root)
        for path in (project_root / "dev_artifacts" / "manual_tests").glob("stage10_step5_part*.ps1")
    )
    manual_result_dirs = sorted(
        _display_path(path, project_root)
        for path in (project_root / "dev_artifacts" / "manual_tests" / "results").glob("stage10_step5_part*")
        if path.is_dir()
    )
    roadmap_outputs = sorted(
        _display_path(path, project_root)
        for path in (project_root / "dev_artifacts" / "roadmap").glob("V1_1_*_stage10_step5_part*.*")
    )
    return {
        "cache_targets": cache_targets,
        "manual_scripts": manual_scripts,
        "manual_result_dirs": manual_result_dirs,
        "roadmap_outputs": roadmap_outputs,
    }


def build_cleanup_commands(inventory: dict[str, list[str]]) -> list[str]:
    commands = [
        'Remove-Item -Recurse -Force "dev_artifacts/cache/pycache" -ErrorAction SilentlyContinue',
        'Remove-Item -Recurse -Force "tests/.tmp" -ErrorAction SilentlyContinue',
    ]
    result_dirs = inventory.get("manual_result_dirs", [])
    if result_dirs:
        commands.append('Remove-Item -Recurse -Force "dev_artifacts/manual_tests/results/stage10_step5_part*" -ErrorAction SilentlyContinue')
    if inventory.get("roadmap_outputs", []):
        commands.append('Remove-Item -Force "dev_artifacts/roadmap/V1_1_*_stage10_step5_part*.*" -ErrorAction SilentlyContinue')
    return commands


def evaluate_cleanup_inventory(
    *,
    signoff_summary: dict[str, object],
    inventory: dict[str, list[str]],
    cleanup_commands: list[str],
) -> dict[str, object]:
    signoff_status = str(signoff_summary.get("signoff_status", "blocked"))
    approval_scope = str(signoff_summary.get("approval_scope", "none"))
    manual_script_count = len(inventory.get("manual_scripts", []))
    result_dir_count = len(inventory.get("manual_result_dirs", []))
    cache_target_count = len(inventory.get("cache_targets", []))
    roadmap_output_count = len(inventory.get("roadmap_outputs", []))
    command_count = len(cleanup_commands)

    blockers: list[str] = []
    if signoff_status != "pass":
        blockers.append(f"signoff_status is `{signoff_status}`")
    if approval_scope != "v1.1_iteration_execution":
        blockers.append(f"approval_scope is `{approval_scope}`")
    if manual_script_count < 11:
        blockers.append(f"manual_script_count is {manual_script_count}, expected >= 11")
    if result_dir_count < 10:
        blockers.append(f"result_dir_count is {result_dir_count}, expected >= 10")
    if cache_target_count == 0:
        blockers.append("cache_target_count is 0")
    if command_count < 3:
        blockers.append(f"cleanup command count is {command_count}, expected >= 3")

    cleanup_status = "ready" if not blockers else "blocked"
    return {
        "cleanup_status": cleanup_status,
        "signoff_status": signoff_status,
        "approval_scope": approval_scope,
        "manual_script_count": manual_script_count,
        "result_dir_count": result_dir_count,
        "cache_target_count": cache_target_count,
        "roadmap_output_count": roadmap_output_count,
        "cleanup_command_count": command_count,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def build_v1_1_cleanup_inventory_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    signoff_summary_path: Path,
    inventory_result: dict[str, object],
    inventory: dict[str, list[str]],
    cleanup_commands: list[str],
) -> str:
    cache_lines = "\n".join(f"- `{item}`" for item in inventory.get("cache_targets", [])) or "- None"
    script_lines = "\n".join(f"- `{item}`" for item in inventory.get("manual_scripts", [])) or "- None"
    result_lines = "\n".join(f"- `{item}`" for item in inventory.get("manual_result_dirs", [])) or "- None"
    roadmap_lines = "\n".join(f"- `{item}`" for item in inventory.get("roadmap_outputs", [])) or "- None"
    command_lines = "\n".join(f"{index + 1}. `{cmd}`" for index, cmd in enumerate(cleanup_commands)) or "1. None"
    blockers = inventory_result.get("blockers", [])
    blocker_lines = "- None" if not blockers else "\n".join(f"- {item}" for item in blockers)
    return f"""# V1.1 Cleanup Inventory

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- Signoff Summary: `{signoff_summary_path}`

## Cleanup Readiness
- cleanup_status: `{inventory_result.get("cleanup_status", "blocked")}`
- signoff_status: `{inventory_result.get("signoff_status", "blocked")}`
- approval_scope: `{inventory_result.get("approval_scope", "none")}`
- manual_script_count: `{inventory_result.get("manual_script_count", 0)}`
- result_dir_count: `{inventory_result.get("result_dir_count", 0)}`
- cache_target_count: `{inventory_result.get("cache_target_count", 0)}`
- roadmap_output_count: `{inventory_result.get("roadmap_output_count", 0)}`
- cleanup_command_count: `{inventory_result.get("cleanup_command_count", 0)}`
- blocker_count: `{inventory_result.get("blocker_count", 0)}`

## Cache Targets
{cache_lines}

## Manual Test Scripts
{script_lines}

## Manual Result Dirs
{result_lines}

## Roadmap Outputs
{roadmap_lines}

## Suggested Cleanup Commands
{command_lines}

## Blockers
{blocker_lines}
"""


def generate_v1_1_cleanup_inventory(
    *,
    version_label: str,
    signoff_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    signoff_summary_path = _resolve_path(signoff_summary_json)
    signoff_summary = _load_json(signoff_summary_json)

    inventory = collect_cleanup_inventory(project_root=PROJECT_ROOT)
    cleanup_commands = build_cleanup_commands(inventory)
    inventory_result = evaluate_cleanup_inventory(
        signoff_summary=signoff_summary,
        inventory=inventory,
        cleanup_commands=cleanup_commands,
    )
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_v1_1_cleanup_inventory_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        signoff_summary_path=signoff_summary_path,
        inventory_result=inventory_result,
        inventory=inventory,
        cleanup_commands=cleanup_commands,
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
        **inventory_result,
        **inventory,
        "cleanup_commands": cleanup_commands,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1.1 cleanup inventory.")
    parser.add_argument("--version-label", default="v1.1", help="Cleanup inventory version label.")
    parser.add_argument(
        "--signoff-summary-json",
        default="dev_artifacts/roadmap/V1_1_iteration_signoff_decision_stage10_step5_part10.summary.json",
        help="V1.1 iteration signoff summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/roadmap/V1_1_cleanup_inventory_latest.md",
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
    target = generate_v1_1_cleanup_inventory(
        version_label=args.version_label.strip() or "v1.1",
        signoff_summary_json=Path(args.signoff_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

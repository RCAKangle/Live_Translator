from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

CORE_CAPABILITY_ITEMS = [
    "System audio can be captured continuously.",
    "Original and translated texts are updated in real time.",
    "Pause/stop/restart flow is available and stable.",
    "Session can be exported to UTF-8 `.txt` with complete content.",
    "Live/video/meeting scenarios are readable and stable.",
]

APP_SHAPE_ITEMS = [
    "Users can launch the app directly after extracting the package.",
    "In API mode, entering API key enables real-time transcription/translation.",
    "In local mode, Ollama availability and model status are detectable.",
    "When Ollama/model is missing, clear guidance and error messages are shown.",
]


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _exists(rel_path: str) -> bool:
    return (PROJECT_ROOT / rel_path).exists()


def _build_rows() -> list[dict[str, object]]:
    core_auto = [
        ["tests/backend/test_wasapi_loopback.py", "tests/backend/test_audio_device_resilience.py"],
        ["tests/integration/test_interface_session_export_workflow.py"],
        ["tests/integration/test_interface_session_export_workflow.py"],
        ["tests/integration/test_interface_session_export_workflow.py"],
        ["tests/backend/test_scenario_validation_quality.py", "tests/backend/test_runtime_stability_monitoring.py"],
    ]
    core_manual = [
        ["dev_artifacts/manual_tests/stage8_real_chain_verify.ps1"],
        ["dev_artifacts/manual_tests/stage8_step5.ps1"],
        ["dev_artifacts/manual_tests/stage9_step5_part4.ps1"],
        ["dev_artifacts/manual_tests/stage9_step5_part4.ps1"],
        ["dev_artifacts/manual_tests/stage8_step4.ps1"],
    ]

    app_auto = [
        ["tests/integration/test_portable_app.py", "tests/integration/test_desktop_shell.py"],
        ["tests/backend/test_onboarding_quickstart_api.py", "tests/integration/test_onboarding_quickstart_workflow.py"],
        ["tests/backend/test_onboarding_quickstart_local.py", "tests/backend/test_onboarding_status.py"],
        ["tests/backend/test_onboarding_quickstart_local.py", "tests/backend/test_onboarding_ui_panel.py"],
    ]
    app_manual = [
        ["dev_artifacts/manual_tests/stage9_step5_part5.ps1"],
        ["dev_artifacts/manual_tests/stage9_step5_part2.ps1"],
        ["dev_artifacts/manual_tests/stage9_step3_part4.ps1"],
        ["dev_artifacts/manual_tests/stage9_step3_part4.ps1"],
    ]

    rows: list[dict[str, object]] = []
    for index, item in enumerate(CORE_CAPABILITY_ITEMS, start=1):
        auto_refs = core_auto[index - 1]
        manual_refs = core_manual[index - 1]
        has_all = all(_exists(path) for path in [*auto_refs, *manual_refs])
        rows.append(
            {
                "group": "core",
                "item_id": f"core_{index}",
                "item": item,
                "auto_refs": auto_refs,
                "manual_refs": manual_refs,
                "status": "ready" if has_all else "missing_evidence",
            }
        )

    for index, item in enumerate(APP_SHAPE_ITEMS, start=1):
        auto_refs = app_auto[index - 1]
        manual_refs = app_manual[index - 1]
        has_all = all(_exists(path) for path in [*auto_refs, *manual_refs])
        rows.append(
            {
                "group": "app_shape",
                "item_id": f"app_shape_{index}",
                "item": item,
                "auto_refs": auto_refs,
                "manual_refs": manual_refs,
                "status": "ready" if has_all else "missing_evidence",
            }
        )
    return rows


def _render_row(item_id: str, item: str, auto_refs: list[str], manual_refs: list[str], status: str) -> str:
    auto_text = "<br>".join(f"`{ref}`" for ref in auto_refs)
    manual_text = "<br>".join(f"`{ref}`" for ref in manual_refs)
    return f"| {item_id} | {item} | {auto_text} | {manual_text} | `{status}` |"


def build_coverage_matrix_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    rows: list[dict[str, object]],
) -> str:
    core_rows = [row for row in rows if row["group"] == "core"]
    app_rows = [row for row in rows if row["group"] == "app_shape"]

    core_table_rows = "\n".join(
        _render_row(
            item_id=str(row["item_id"]),
            item=str(row["item"]),
            auto_refs=list(row["auto_refs"]),
            manual_refs=list(row["manual_refs"]),
            status=str(row["status"]),
        )
        for row in core_rows
    )
    app_table_rows = "\n".join(
        _render_row(
            item_id=str(row["item_id"]),
            item=str(row["item"]),
            auto_refs=list(row["auto_refs"]),
            manual_refs=list(row["manual_refs"]),
            status=str(row["status"]),
        )
        for row in app_rows
    )

    return f"""# V1 Acceptance Coverage Matrix

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`

## Core Capabilities
| Item ID | Requirement Item | Automated Evidence | Manual Evidence | Status |
| --- | --- | --- | --- | --- |
{core_table_rows}

## App Shape
| Item ID | Requirement Item | Automated Evidence | Manual Evidence | Status |
| --- | --- | --- | --- | --- |
{app_table_rows}
"""


def generate_coverage_matrix(
    *,
    version_label: str,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    rows = _build_rows()
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_coverage_matrix_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        rows=rows,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    total = len(rows)
    ready = sum(1 for row in rows if row["status"] == "ready")
    missing = total - ready
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "markdown_path": str(markdown_path),
        "total_item_count": total,
        "ready_item_count": ready,
        "missing_evidence_count": missing,
        "rows": rows,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance coverage matrix.")
    parser.add_argument("--version-label", default="v1", help="Coverage matrix version label.")
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_coverage_matrix_latest.md",
        help="Output markdown file path.",
    )
    parser.add_argument(
        "--summary-json-file",
        default="",
        help="Optional summary json output path. Defaults to output markdown with .json suffix.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    target = generate_coverage_matrix(
        version_label=args.version_label.strip() or "v1",
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

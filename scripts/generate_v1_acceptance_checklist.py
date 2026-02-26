from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REQUIREMENTS_FILE = PROJECT_ROOT / "Context" / "实时翻译器需求文档.md"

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


def _render_check_items(items: list[str]) -> str:
    return "\n".join(f"- [ ] {item}" for item in items)


def build_acceptance_checklist_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    requirements_file: Path,
) -> str:
    return f"""# V1 Core Acceptance Checklist

- 版本标识：`{version_label}`
- 生成时间（UTC）：`{generated_at_utc}`
- 需求文档：`{requirements_file}`

## Core Capabilities (Requirement Section 9)
{_render_check_items(CORE_CAPABILITY_ITEMS)}

## App Shape (Requirement Section 12.6)
{_render_check_items(APP_SHAPE_ITEMS)}

## Evidence Notes
- [ ] Record automated test commands and outcomes.
- [ ] Record manual verification scripts and report paths.
- [ ] Mark blocker issues and final decisions.
"""


def generate_acceptance_checklist(
    *,
    version_label: str,
    output_file: Path,
    requirements_file: Path | None = None,
    summary_json_file: Path | None = None,
) -> Path:
    resolved_requirements = _resolve_path(requirements_file or DEFAULT_REQUIREMENTS_FILE)
    if not resolved_requirements.exists():
        raise FileNotFoundError(f"requirements file not found: {resolved_requirements}")

    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_acceptance_checklist_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        requirements_file=resolved_requirements,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        "requirements_file": str(resolved_requirements),
        "markdown_path": str(markdown_path),
        "core_capability_item_count": len(CORE_CAPABILITY_ITEMS),
        "app_shape_item_count": len(APP_SHAPE_ITEMS),
        "total_item_count": len(CORE_CAPABILITY_ITEMS) + len(APP_SHAPE_ITEMS),
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance checklist from requirements baseline.")
    parser.add_argument("--version-label", default="v1", help="Checklist version label.")
    parser.add_argument(
        "--requirements-file",
        default=str(DEFAULT_REQUIREMENTS_FILE.relative_to(PROJECT_ROOT)),
        help="Requirements markdown path (relative to project root if not absolute).",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_checklist_latest.md",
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
    target = generate_acceptance_checklist(
        version_label=args.version_label.strip() or "v1",
        output_file=Path(args.output_file),
        requirements_file=Path(args.requirements_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

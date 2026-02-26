from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _default_releases_root() -> Path:
    return PROJECT_ROOT / "dev_artifacts" / "releases"


def _resolve_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return (PROJECT_ROOT / path).resolve()


def _discover_latest_release_dir(releases_root: Path) -> Path | None:
    if not releases_root.exists():
        return None
    candidates = [
        item
        for item in releases_root.iterdir()
        if item.is_dir() and item.name.startswith("LiveTranslator_windows_x64_v")
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0]


def _parse_version_from_release_dir_name(name: str) -> str:
    marker = "_v"
    if marker in name:
        return name.split(marker, 1)[1]
    return name


def _load_release_manifest(release_dir: Path) -> dict[str, object]:
    manifest_path = release_dir / "release_manifest.json"
    if not manifest_path.exists():
        return {}
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}


def _collect_stage9_reports(root: Path) -> list[str]:
    results_root = root / "dev_artifacts" / "manual_tests" / "results"
    if not results_root.exists():
        return []
    report_paths = sorted(
        results_root.glob("stage9_*/*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    limited = report_paths[:8]
    return [str(path.relative_to(root)) for path in limited]


def _collect_stage9_manual_scripts(root: Path) -> list[str]:
    scripts_root = root / "dev_artifacts" / "manual_tests"
    if not scripts_root.exists():
        return []
    script_paths = sorted(
        scripts_root.glob("stage9*.ps1"),
        key=lambda path: path.name.lower(),
    )
    limited = script_paths[:20]
    return [str(path.relative_to(root)) for path in limited]


def _display_path(path: Path | None) -> str:
    if path is None:
        return "(not found)"
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def build_release_notes_markdown(
    *,
    version: str,
    release_date_utc: str,
    release_dir: Path | None,
    manifest: dict[str, object],
    stage9_reports: list[str],
    stage9_scripts: list[str],
) -> str:
    package_path = _display_path(release_dir)
    entrypoint = str(manifest.get("entrypoint", "LiveTranslator.exe"))
    platform = str(manifest.get("platform", "windows-x64"))
    launchers = manifest.get("launchers", [])
    if not isinstance(launchers, list):
        launchers = []

    verification_lines = "\n".join(f"- `{path}`" for path in stage9_reports) or "- (no stage9 reports found)"
    script_lines = "\n".join(f"- `{path}`" for path in stage9_scripts) or "- (no stage9 scripts found)"
    launcher_line = ", ".join(str(item) for item in launchers) if launchers else "(none)"

    return f"""# Live Translator Release Notes

## Version Info
- Version: `{version}`
- Release Date (UTC): `{release_date_utc}`
- Platform: `{platform}`
- Package Directory: `{package_path}`
- Entrypoint: `{entrypoint}`
- Launchers: {launcher_line}

## Changelog
- Added portable desktop release workflow with runtime layout support.
- Added onboarding quickstart flow for API mode and local mode guidance.
- Improved manual validation coverage for stage9 packaging and onboarding workflows.

## Known Issues
- Local quickstart depends on local Ollama installation and model availability.
- API mode requires valid provider API key and reachable network endpoint.
- Packaged size may include extra runtime dependencies from current Python environment.

## Troubleshooting
1. If app startup fails, run `Start-LiveTranslator.ps1 -NoBrowser` and inspect `runtime/logs/backend.log`.
2. If onboarding shows local dependency missing, run `ollama --version` then `ollama pull <model>`.
3. If transcription/translation is empty in API mode, re-check API key via Basic Settings and retry.

## Quick Start
1. Launch `LiveTranslator.exe` (or `Start-LiveTranslator.ps1`) and open `http://127.0.0.1:18080/ui`.
2. In `Quick Start Guide`, click `Switch To API Mode` and then `Quick Setup API` to save provider API key.
3. If needed, open `Basic Settings` panel to update API base URL, model, or switch to local mode.

## Blank-Machine Validation Checklist
1. Extract the release package to a writable folder and start `Start-LiveTranslator.ps1 -NoBrowser`.
2. Verify backend health endpoint `http://127.0.0.1:18080/health` returns status `ok`.
3. Open `http://127.0.0.1:18080/ui`, complete onboarding via `Quick Setup API` or local quickstart.
4. Confirm `runtime/config/app_config.json` and `runtime/logs/backend.log` are created after first launch.
5. Restart app and ensure onboarding status and runtime mode remain consistent.

## Validation Script Index
{script_lines}

## Verification Evidence
{verification_lines}
"""


def generate_release_notes(
    *,
    version: str | None,
    output_file: Path,
    release_dir: Path | None = None,
    summary_json_file: Path | None = None,
    sync_to_release: bool = True,
    releases_root: Path | None = None,
) -> Path:
    effective_releases_root = releases_root or _default_releases_root()
    selected_release_dir: Path | None
    if release_dir is not None:
        selected_release_dir = _resolve_path(release_dir)
    else:
        selected_release_dir = _discover_latest_release_dir(effective_releases_root)
    manifest = _load_release_manifest(selected_release_dir) if selected_release_dir is not None else {}

    resolved_version = version
    if not resolved_version:
        manifest_version = manifest.get("version")
        if isinstance(manifest_version, str) and manifest_version.strip():
            resolved_version = manifest_version.strip()
    if not resolved_version and selected_release_dir is not None:
        resolved_version = _parse_version_from_release_dir_name(selected_release_dir.name)
    if not resolved_version:
        resolved_version = "unknown"

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stage9_reports = _collect_stage9_reports(PROJECT_ROOT)
    stage9_scripts = _collect_stage9_manual_scripts(PROJECT_ROOT)
    markdown = build_release_notes_markdown(
        version=resolved_version,
        release_date_utc=now_utc,
        release_dir=selected_release_dir,
        manifest=manifest,
        stage9_reports=stage9_reports,
        stage9_scripts=stage9_scripts,
    )
    target = _resolve_path(output_file)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markdown, encoding="utf-8")

    package_notes_path: Path | None = None
    if sync_to_release and selected_release_dir is not None and selected_release_dir.exists():
        package_notes_path = selected_release_dir / "RELEASE_NOTES.md"
        package_notes_path.write_text(markdown, encoding="utf-8")

    summary_target = _resolve_path(summary_json_file) if summary_json_file is not None else target.with_suffix(".json")
    summary_target.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "version": resolved_version,
        "release_date_utc": now_utc,
        "markdown_path": _display_path(target),
        "release_dir": _display_path(selected_release_dir),
        "release_manifest_found": bool(manifest),
        "package_notes_path": _display_path(package_notes_path),
        "verification_report_count": len(stage9_reports),
        "verification_reports": stage9_reports,
        "manual_script_count": len(stage9_scripts),
        "manual_scripts": stage9_scripts,
    }
    summary_target.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate release notes markdown from stage9 artifacts.")
    parser.add_argument("--version", default="", help="Release version label.")
    parser.add_argument(
        "--release-dir",
        default="",
        help="Optional release package directory. Relative path is based on project root.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/releases/release_notes/ReleaseNotes_latest.md",
        help="Output markdown path, relative to project root when not absolute.",
    )
    parser.add_argument(
        "--summary-json-file",
        default="",
        help="Optional output json summary path. Defaults to output markdown with .json suffix.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    target = generate_release_notes(
        version=args.version.strip() or None,
        output_file=Path(args.output_file),
        release_dir=Path(args.release_dir) if args.release_dir.strip() else None,
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

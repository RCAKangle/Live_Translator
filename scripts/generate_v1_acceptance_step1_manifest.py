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


def _collect_path_entries(summary_name: str, summary_path: Path, payload: dict[str, object]) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = [
        {
            "source": summary_name,
            "key": "__summary_file__",
            "path": str(summary_path),
            "exists": summary_path.exists(),
        }
    ]
    for key, value in payload.items():
        if not isinstance(value, str):
            continue
        if not (key.endswith("_path") or key.endswith("_file")):
            continue
        path = _resolve_path(Path(value))
        entries.append(
            {
                "source": summary_name,
                "key": key,
                "path": str(path),
                "exists": path.exists(),
            }
        )
    return entries


def evaluate_manifest(entries: list[dict[str, object]], readiness_summary: dict[str, object]) -> dict[str, object]:
    total = len(entries)
    missing = sum(1 for item in entries if not bool(item.get("exists", False)))
    readiness_status = str(readiness_summary.get("step1_status", "blocked"))
    reasons: list[str] = []
    if missing > 0:
        reasons.append(f"Found {missing} missing evidence path(s).")
    if readiness_status != "pass":
        reasons.append(f"Step1 readiness status is `{readiness_status}`.")
    manifest_status = "pass" if not reasons else "blocked"
    return {
        "manifest_status": manifest_status,
        "total_evidence_count": total,
        "missing_evidence_count": missing,
        "readiness_step1_status": readiness_status,
        "blocking_reasons": reasons,
    }


def build_manifest_markdown(
    *,
    version_label: str,
    generated_at_utc: str,
    manifest_result: dict[str, object],
    entries: list[dict[str, object]],
) -> str:
    rows = "\n".join(
        f"| {entry['source']} | {entry['key']} | `{entry['path']}` | `{entry['exists']}` |" for entry in entries
    )
    reasons = manifest_result.get("blocking_reasons", [])
    reasons_section = "- None" if not reasons else "\n".join(f"- {item}" for item in reasons)
    return f"""# V1 Acceptance Step1 Evidence Manifest

- Version Label: `{version_label}`
- Generated At (UTC): `{generated_at_utc}`
- manifest_status: `{manifest_result.get("manifest_status", "blocked")}`
- total_evidence_count: `{manifest_result.get("total_evidence_count", 0)}`
- missing_evidence_count: `{manifest_result.get("missing_evidence_count", 0)}`
- readiness_step1_status: `{manifest_result.get("readiness_step1_status", "blocked")}`

## Evidence Entries
| Source | Key | Path | Exists |
| --- | --- | --- | --- |
{rows}

## Blocking Reasons
{reasons_section}
"""


def generate_step1_manifest(
    *,
    version_label: str,
    checklist_summary_json: Path,
    coverage_summary_json: Path,
    gate_summary_json: Path,
    readiness_summary_json: Path,
    output_file: Path,
    summary_json_file: Path | None = None,
) -> Path:
    summary_inputs = {
        "checklist": _resolve_path(checklist_summary_json),
        "coverage": _resolve_path(coverage_summary_json),
        "gate": _resolve_path(gate_summary_json),
        "readiness": _resolve_path(readiness_summary_json),
    }
    loaded = {name: _load_json(path) for name, path in summary_inputs.items()}

    entries: list[dict[str, object]] = []
    for name, path in summary_inputs.items():
        payload = loaded[name]
        entries.extend(_collect_path_entries(name, path, payload))

    manifest_result = evaluate_manifest(entries=entries, readiness_summary=loaded["readiness"])
    generated_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    markdown = build_manifest_markdown(
        version_label=version_label,
        generated_at_utc=generated_at_utc,
        manifest_result=manifest_result,
        entries=entries,
    )

    markdown_path = _resolve_path(output_file)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(markdown, encoding="utf-8")

    summary_path = _resolve_path(summary_json_file) if summary_json_file is not None else markdown_path.with_suffix(".json")
    summary_payload = {
        "version_label": version_label,
        "generated_at_utc": generated_at_utc,
        **manifest_result,
        "entries": entries,
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate V1 acceptance step1 evidence manifest.")
    parser.add_argument("--version-label", default="v1", help="Manifest version label.")
    parser.add_argument(
        "--checklist-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part4.summary.json",
        help="Checklist summary json path.",
    )
    parser.add_argument(
        "--coverage-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part4.summary.json",
        help="Coverage summary json path.",
    )
    parser.add_argument(
        "--gate-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_blocker_gate_stage10_step1_part4.summary.json",
        help="Gate summary json path.",
    )
    parser.add_argument(
        "--readiness-summary-json",
        default="dev_artifacts/acceptance/V1_acceptance_step1_readiness_stage10_step1_part4.summary.json",
        help="Readiness summary json path.",
    )
    parser.add_argument(
        "--output-file",
        default="dev_artifacts/acceptance/V1_acceptance_step1_manifest_latest.md",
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
    target = generate_step1_manifest(
        version_label=args.version_label.strip() or "v1",
        checklist_summary_json=Path(args.checklist_summary_json),
        coverage_summary_json=Path(args.coverage_summary_json),
        gate_summary_json=Path(args.gate_summary_json),
        readiness_summary_json=Path(args.readiness_summary_json),
        output_file=Path(args.output_file),
        summary_json_file=Path(args.summary_json_file) if args.summary_json_file.strip() else None,
    )
    print(str(target))


if __name__ == "__main__":
    main()

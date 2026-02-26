import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_iteration_manifest import (
    build_required_artifacts,
    build_v1_1_iteration_manifest_markdown,
    evaluate_iteration_manifest,
    generate_v1_1_iteration_manifest,
)


class V11IterationManifestGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_iteration_manifest_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_required_artifacts_detects_missing(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            existing_summary = temp_dir / "a.summary.json"
            existing_markdown = temp_dir / "a.md"
            existing_summary.write_text("{}\n", encoding="utf-8")
            existing_markdown.write_text("# a\n", encoding="utf-8")
            missing_summary = temp_dir / "b.summary.json"

            artifacts = build_required_artifacts(
                summary_paths={
                    "A": existing_summary,
                    "B": missing_summary,
                }
            )
            self.assertEqual(len(artifacts), 2)
            self.assertEqual(artifacts[0]["artifact_status"], "ready")
            self.assertEqual(artifacts[1]["artifact_status"], "missing")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_evaluate_iteration_manifest_ready(self) -> None:
        result = evaluate_iteration_manifest(
            backlog_summary={"backlog_status": "ready"},
            milestone_summary={"plan_status": "ready"},
            risk_summary={"register_status": "ready"},
            sequence_summary={"sequence_status": "ready"},
            kickoff_summary={"kickoff_status": "ready"},
            execution_brief_summary={"start_decision": "go"},
            owner_matrix_summary={"matrix_status": "ready"},
            artifacts=[{"artifact_status": "ready"}] * 7,
        )
        self.assertEqual(result["manifest_status"], "ready")
        self.assertEqual(result["missing_artifact_count"], 0)

    def test_generate_v1_1_iteration_manifest_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            def write_pair(stem: str, payload: dict[str, object]) -> Path:
                summary = temp_dir / f"{stem}.summary.json"
                markdown = temp_dir / f"{stem}.md"
                summary.write_text(json.dumps(payload) + "\n", encoding="utf-8")
                markdown.write_text(f"# {stem}\n", encoding="utf-8")
                return summary

            backlog = write_pair("backlog", {"backlog_status": "ready"})
            milestone = write_pair("milestone", {"plan_status": "ready"})
            risk = write_pair("risk", {"register_status": "ready"})
            sequence = write_pair("sequence", {"sequence_status": "ready"})
            kickoff = write_pair("kickoff", {"kickoff_status": "ready"})
            brief = write_pair("brief", {"start_decision": "go"})
            matrix = write_pair("matrix", {"matrix_status": "ready"})

            markdown = temp_dir / "manifest.md"
            summary = temp_dir / "manifest.summary.json"
            output = generate_v1_1_iteration_manifest(
                version_label="stage10-step5-part8",
                backlog_summary_json=backlog,
                milestone_summary_json=milestone,
                risk_summary_json=risk,
                sequence_summary_json=sequence,
                kickoff_summary_json=kickoff,
                execution_brief_summary_json=brief,
                owner_matrix_summary_json=matrix,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("manifest_status"), "ready")
            self.assertEqual(payload.get("required_artifact_count"), 7)
            self.assertEqual(payload.get("missing_artifact_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_iteration_manifest_markdown(
            version_label="stage10-step5-part8",
            generated_at_utc="2026-02-25T21:20:00Z",
            manifest_result={
                "manifest_status": "ready",
                "backlog_status": "ready",
                "plan_status": "ready",
                "register_status": "ready",
                "sequence_status": "ready",
                "kickoff_status": "ready",
                "start_decision": "go",
                "matrix_status": "ready",
                "required_artifact_count": 7,
                "missing_artifact_count": 0,
                "blocker_count": 0,
                "blockers": [],
            },
            artifacts=[
                {
                    "artifact_id": "A",
                    "artifact_status": "ready",
                    "summary_exists": True,
                    "markdown_exists": True,
                    "summary_path": "a.summary.json",
                    "markdown_path": "a.md",
                }
            ],
        )
        self.assertIn("## Manifest Readiness", content)
        self.assertIn("## Required Artifacts", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

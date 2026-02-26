import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_step1_manifest import (
    build_manifest_markdown,
    evaluate_manifest,
    generate_step1_manifest,
)


class V1AcceptanceStep1ManifestGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_step1_manifest_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_manifest_pass(self) -> None:
        result = evaluate_manifest(
            entries=[{"exists": True}, {"exists": True}],
            readiness_summary={"step1_status": "pass"},
        )
        self.assertEqual(result["manifest_status"], "pass")
        self.assertEqual(result["missing_evidence_count"], 0)

    def test_generate_step1_manifest_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            checklist_summary = temp_dir / "checklist.summary.json"
            coverage_summary = temp_dir / "coverage.summary.json"
            gate_summary = temp_dir / "gate.summary.json"
            readiness_summary = temp_dir / "readiness.summary.json"
            evidence_file = temp_dir / "dummy.md"
            evidence_file.write_text("# ok\n", encoding="utf-8")

            checklist_summary.write_text(
                json.dumps({"total_item_count": 9, "markdown_path": str(evidence_file)}) + "\n",
                encoding="utf-8",
            )
            coverage_summary.write_text(
                json.dumps({"total_item_count": 9, "ready_item_count": 9, "missing_evidence_count": 0}) + "\n",
                encoding="utf-8",
            )
            gate_summary.write_text(
                json.dumps({"gate_status": "pass", "coverage_summary_path": str(coverage_summary)}) + "\n",
                encoding="utf-8",
            )
            readiness_summary.write_text(
                json.dumps({"step1_status": "pass", "gate_summary_path": str(gate_summary)}) + "\n",
                encoding="utf-8",
            )

            markdown_path = temp_dir / "manifest.md"
            summary_path = temp_dir / "manifest.summary.json"
            output = generate_step1_manifest(
                version_label="stage10-step1-part5",
                checklist_summary_json=checklist_summary,
                coverage_summary_json=coverage_summary,
                gate_summary_json=gate_summary,
                readiness_summary_json=readiness_summary,
                output_file=markdown_path,
                summary_json_file=summary_path,
            )

            self.assertTrue(output.exists())
            self.assertTrue(summary_path.exists())
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertIn("V1 Acceptance Step1 Evidence Manifest", markdown)

            payload = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("manifest_status"), "pass")
            self.assertGreaterEqual(int(payload.get("total_evidence_count", 0)), 4)
            self.assertEqual(payload.get("readiness_step1_status"), "pass")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_manifest_markdown_sections(self) -> None:
        content = build_manifest_markdown(
            version_label="stage10-step1-part5",
            generated_at_utc="2026-02-25T14:30:00Z",
            manifest_result={
                "manifest_status": "blocked",
                "total_evidence_count": 2,
                "missing_evidence_count": 1,
                "readiness_step1_status": "blocked",
                "blocking_reasons": ["Found 1 missing evidence path(s)."],
            },
            entries=[
                {"source": "checklist", "key": "__summary_file__", "path": "a.json", "exists": True},
                {"source": "coverage", "key": "markdown_path", "path": "b.md", "exists": False},
            ],
        )
        self.assertIn("## Evidence Entries", content)
        self.assertIn("## Blocking Reasons", content)


if __name__ == "__main__":
    unittest.main()

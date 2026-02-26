import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_step1_report import (
    build_step1_report_markdown,
    evaluate_step1_readiness,
    generate_step1_report,
)


class V1AcceptanceStep1ReportGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_step1_report_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_step1_readiness_pass(self) -> None:
        readiness = evaluate_step1_readiness(
            checklist_summary={"total_item_count": 9},
            coverage_summary={"total_item_count": 9, "ready_item_count": 9, "missing_evidence_count": 0},
            gate_summary={"gate_status": "pass"},
        )
        self.assertEqual(readiness["step1_status"], "pass")
        self.assertEqual(readiness["missing_evidence_count"], 0)
        self.assertEqual(readiness["blocking_reasons"], [])

    def test_generate_step1_report_writes_markdown_and_summary(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            checklist = temp_dir / "checklist.summary.json"
            coverage = temp_dir / "coverage.summary.json"
            gate = temp_dir / "gate.summary.json"
            markdown = temp_dir / "step1_readiness.md"
            summary = temp_dir / "step1_readiness.summary.json"

            checklist.write_text(json.dumps({"total_item_count": 9}) + "\n", encoding="utf-8")
            coverage.write_text(
                json.dumps({"total_item_count": 9, "ready_item_count": 9, "missing_evidence_count": 0}) + "\n",
                encoding="utf-8",
            )
            gate.write_text(json.dumps({"gate_status": "pass"}) + "\n", encoding="utf-8")

            output = generate_step1_report(
                version_label="stage10-step1-part4",
                checklist_summary_json=checklist,
                coverage_summary_json=coverage,
                gate_summary_json=gate,
                output_file=markdown,
                summary_json_file=summary,
            )

            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Acceptance Step1 Readiness Report", content)
            self.assertIn("stage10-step1-part4", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("step1_status"), "pass")
            self.assertEqual(payload.get("checklist_total_item_count"), 9)
            self.assertEqual(payload.get("coverage_total_item_count"), 9)
            self.assertEqual(payload.get("gate_status"), "pass")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_step1_report_markdown_sections(self) -> None:
        content = build_step1_report_markdown(
            version_label="stage10-step1-part4",
            generated_at_utc="2026-02-25T14:20:00Z",
            checklist_summary_path=Path("dev_artifacts/acceptance/checklist.summary.json"),
            coverage_summary_path=Path("dev_artifacts/acceptance/coverage.summary.json"),
            gate_summary_path=Path("dev_artifacts/acceptance/gate.summary.json"),
            readiness={
                "step1_status": "blocked",
                "checklist_total_item_count": 9,
                "coverage_total_item_count": 8,
                "ready_item_count": 8,
                "missing_evidence_count": 1,
                "gate_status": "blocked",
                "blocking_reasons": ["Coverage missing evidence count is 1."],
            },
        )
        self.assertIn("## Input Summaries", content)
        self.assertIn("## Readiness Result", content)
        self.assertIn("## Blocking Reasons", content)


if __name__ == "__main__":
    unittest.main()

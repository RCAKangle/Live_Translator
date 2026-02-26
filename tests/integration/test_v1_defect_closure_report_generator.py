import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_defect_closure_report import (
    build_closure_markdown,
    evaluate_defect_closure,
    generate_defect_closure_report,
)


class V1DefectClosureReportGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_defect_closure_report_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_defect_closure_pass(self) -> None:
        result = evaluate_defect_closure(
            {
                "triage_status": "pass",
                "issue_total_count": 0,
                "issue_open_count": 0,
                "blocker_open_count": 0,
            }
        )
        self.assertEqual(result["closure_status"], "pass")
        self.assertEqual(result["closure_blockers"], [])

    def test_evaluate_defect_closure_blocked(self) -> None:
        result = evaluate_defect_closure(
            {
                "triage_status": "blocked",
                "issue_total_count": 3,
                "issue_open_count": 2,
                "blocker_open_count": 1,
            }
        )
        self.assertEqual(result["closure_status"], "blocked")
        self.assertGreaterEqual(len(result["closure_blockers"]), 1)

    def test_generate_defect_closure_report_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            triage = temp_dir / "triage.summary.json"
            triage.write_text(
                json.dumps(
                    {
                        "triage_status": "pass",
                        "issue_total_count": 0,
                        "issue_open_count": 0,
                        "blocker_open_count": 0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            markdown = temp_dir / "closure.md"
            summary = temp_dir / "closure.summary.json"
            output = generate_defect_closure_report(
                version_label="stage10-step2-part2",
                triage_summary_json=triage,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Defect Closure Report", content)
            self.assertIn("stage10-step2-part2", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("closure_status"), "pass")
            self.assertEqual(payload.get("blocker_open_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_closure_markdown_contains_sections(self) -> None:
        content = build_closure_markdown(
            version_label="stage10-step2-part2",
            generated_at_utc="2026-02-25T16:20:00Z",
            triage_summary_path=Path("dev_artifacts/acceptance/triage.summary.json"),
            closure_result={
                "closure_status": "pass",
                "triage_status": "pass",
                "issue_total_count": 0,
                "issue_open_count": 0,
                "resolved_issue_count": 0,
                "blocker_open_count": 0,
                "closure_blockers": [],
            },
        )
        self.assertIn("## Closure Result", content)
        self.assertIn("## Closure Blockers", content)


if __name__ == "__main__":
    unittest.main()

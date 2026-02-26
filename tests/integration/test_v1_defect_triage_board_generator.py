import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_defect_triage_board import (
    build_triage_markdown,
    derive_default_issues,
    evaluate_triage,
    generate_defect_triage_board,
)


class V1DefectTriageBoardGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_defect_triage_board_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_triage_pass_when_no_issue(self) -> None:
        result = evaluate_triage([])
        self.assertEqual(result["triage_status"], "pass")
        self.assertEqual(result["blocker_open_count"], 0)
        self.assertEqual(result["issue_total_count"], 0)

    def test_derive_default_issues_creates_blocker_when_status_not_pass(self) -> None:
        issues = derive_default_issues(
            readiness_summary={"step1_status": "blocked", "gate_status": "blocked"},
            manifest_summary={"missing_evidence_count": 2},
        )
        self.assertGreaterEqual(len(issues), 2)
        self.assertTrue(all(item.get("severity") == "blocker" for item in issues))

    def test_generate_defect_triage_board_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            readiness = temp_dir / "readiness.summary.json"
            manifest = temp_dir / "manifest.summary.json"
            markdown = temp_dir / "triage.md"
            summary = temp_dir / "triage.summary.json"

            readiness.write_text(json.dumps({"step1_status": "pass", "gate_status": "pass"}) + "\n", encoding="utf-8")
            manifest.write_text(json.dumps({"missing_evidence_count": 0}) + "\n", encoding="utf-8")

            output = generate_defect_triage_board(
                version_label="stage10-step2-part1",
                readiness_summary_json=readiness,
                manifest_summary_json=manifest,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Defect Triage Board", content)
            self.assertIn("stage10-step2-part1", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("triage_status"), "pass")
            self.assertEqual(payload.get("issue_total_count"), 0)
            self.assertEqual(payload.get("blocker_open_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_triage_markdown_contains_sections(self) -> None:
        content = build_triage_markdown(
            version_label="stage10-step2-part1",
            generated_at_utc="2026-02-25T16:00:00Z",
            readiness_summary_path=Path("dev_artifacts/acceptance/readiness.summary.json"),
            manifest_summary_path=Path("dev_artifacts/acceptance/manifest.summary.json"),
            triage_result={
                "triage_status": "blocked",
                "issue_total_count": 1,
                "issue_open_count": 1,
                "blocker_open_count": 1,
                "severity_counts": {"blocker": 1, "high": 0, "medium": 0, "low": 0},
            },
            issues=[
                {
                    "id": "V1-STEP1-READINESS",
                    "severity": "blocker",
                    "status": "open",
                    "title": "Step1 readiness is not pass.",
                    "source": "step1_readiness_summary",
                    "suggestion": "Fix and retry.",
                }
            ],
        )
        self.assertIn("## Triage Result", content)
        self.assertIn("## Issue Table", content)


if __name__ == "__main__":
    unittest.main()

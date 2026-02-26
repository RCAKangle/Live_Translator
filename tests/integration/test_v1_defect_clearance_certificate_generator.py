import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_defect_clearance_certificate import (
    build_certificate_markdown,
    evaluate_clearance,
    generate_defect_clearance_certificate,
)


class V1DefectClearanceCertificateGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_defect_clearance_certificate_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_clearance_pass(self) -> None:
        result = evaluate_clearance(
            triage_summary={"triage_status": "pass"},
            closure_summary={
                "closure_status": "pass",
                "issue_total_count": 0,
                "issue_open_count": 0,
                "blocker_open_count": 0,
            },
        )
        self.assertEqual(result["certificate_status"], "pass")
        self.assertEqual(result["clearance_blockers"], [])

    def test_evaluate_clearance_blocked_when_open_issue(self) -> None:
        result = evaluate_clearance(
            triage_summary={"triage_status": "pass"},
            closure_summary={
                "closure_status": "pass",
                "issue_total_count": 2,
                "issue_open_count": 1,
                "blocker_open_count": 0,
            },
        )
        self.assertEqual(result["certificate_status"], "blocked")
        self.assertGreaterEqual(len(result["clearance_blockers"]), 1)

    def test_generate_defect_clearance_certificate_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            triage = temp_dir / "triage.summary.json"
            closure = temp_dir / "closure.summary.json"
            triage.write_text(json.dumps({"triage_status": "pass"}) + "\n", encoding="utf-8")
            closure.write_text(
                json.dumps(
                    {
                        "closure_status": "pass",
                        "issue_total_count": 0,
                        "issue_open_count": 0,
                        "blocker_open_count": 0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "certificate.md"
            summary = temp_dir / "certificate.summary.json"
            output = generate_defect_clearance_certificate(
                version_label="stage10-step2-part3",
                triage_summary_json=triage,
                closure_summary_json=closure,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Defect Clearance Certificate", content)
            self.assertIn("stage10-step2-part3", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("certificate_status"), "pass")
            self.assertEqual(payload.get("issue_open_count"), 0)
            self.assertEqual(payload.get("blocker_open_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_certificate_markdown_contains_sections(self) -> None:
        content = build_certificate_markdown(
            version_label="stage10-step2-part3",
            generated_at_utc="2026-02-25T16:40:00Z",
            triage_summary_path=Path("dev_artifacts/acceptance/triage.summary.json"),
            closure_summary_path=Path("dev_artifacts/acceptance/closure.summary.json"),
            clearance_result={
                "certificate_status": "pass",
                "triage_status": "pass",
                "closure_status": "pass",
                "issue_total_count": 0,
                "issue_open_count": 0,
                "blocker_open_count": 0,
                "clearance_blockers": [],
            },
        )
        self.assertIn("## Clearance Result", content)
        self.assertIn("## Clearance Blockers", content)


if __name__ == "__main__":
    unittest.main()

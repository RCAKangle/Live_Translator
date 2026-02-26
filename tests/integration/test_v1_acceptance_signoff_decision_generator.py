import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_signoff_decision import (
    build_signoff_markdown,
    evaluate_signoff_decision,
    generate_v1_acceptance_signoff_decision,
)


class V1AcceptanceSignoffDecisionGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_signoff_decision_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_signoff_decision_pass(self) -> None:
        result = evaluate_signoff_decision(
            acceptance_summary={"acceptance_status": "pass"},
            review_summary={"review_status": "pass", "signoff_recommended": True},
            clearance_summary={"certificate_status": "pass", "blocker_open_count": 0, "issue_open_count": 0},
        )
        self.assertEqual(result["signoff_status"], "pass")
        self.assertTrue(result["release_ready"])
        self.assertEqual(result["blocker_count"], 0)

    def test_evaluate_signoff_decision_blocked(self) -> None:
        result = evaluate_signoff_decision(
            acceptance_summary={"acceptance_status": "blocked"},
            review_summary={"review_status": "blocked", "signoff_recommended": False},
            clearance_summary={"certificate_status": "pass", "blocker_open_count": 0, "issue_open_count": 1},
        )
        self.assertEqual(result["signoff_status"], "blocked")
        self.assertFalse(result["release_ready"])
        self.assertGreaterEqual(result["blocker_count"], 1)

    def test_generate_v1_acceptance_signoff_decision_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            acceptance = temp_dir / "acceptance.summary.json"
            review = temp_dir / "review.summary.json"
            clearance = temp_dir / "clearance.summary.json"
            acceptance.write_text(json.dumps({"acceptance_status": "pass"}) + "\n", encoding="utf-8")
            review.write_text(json.dumps({"review_status": "pass", "signoff_recommended": True}) + "\n", encoding="utf-8")
            clearance.write_text(
                json.dumps({"certificate_status": "pass", "blocker_open_count": 0, "issue_open_count": 0}) + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "signoff.md"
            summary = temp_dir / "signoff.summary.json"
            output = generate_v1_acceptance_signoff_decision(
                version_label="stage10-step3-part3",
                acceptance_summary_json=acceptance,
                review_summary_json=review,
                clearance_summary_json=clearance,
                output_file=markdown,
                summary_json_file=summary,
            )

            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Acceptance Signoff Decision", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("signoff_status"), "pass")
            self.assertTrue(payload.get("release_ready"))
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_signoff_markdown_contains_sections(self) -> None:
        content = build_signoff_markdown(
            version_label="stage10-step3-part3",
            generated_at_utc="2026-02-25T17:40:00Z",
            acceptance_summary_path=Path("dev_artifacts/acceptance/acceptance.summary.json"),
            review_summary_path=Path("dev_artifacts/acceptance/review.summary.json"),
            clearance_summary_path=Path("dev_artifacts/acceptance/clearance.summary.json"),
            signoff_result={
                "signoff_status": "pass",
                "release_ready": True,
                "acceptance_status": "pass",
                "review_status": "pass",
                "signoff_recommended": True,
                "certificate_status": "pass",
                "blocker_open_count": 0,
                "issue_open_count": 0,
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Signoff Result", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_iteration_signoff_decision import (
    build_signoff_checks,
    build_v1_1_iteration_signoff_markdown,
    evaluate_iteration_signoff,
    generate_v1_1_iteration_signoff_decision,
)


class V11IterationSignoffDecisionGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_iteration_signoff_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_signoff_checks_all_pass(self) -> None:
        checks = build_signoff_checks(
            manifest_summary={"manifest_status": "ready"},
            handover_summary={"handover_status": "ready", "start_decision": "go", "blocked_action_count": 0},
            owner_matrix_summary={"matrix_status": "ready"},
        )
        self.assertEqual(len(checks), 5)
        self.assertTrue(all(str(item["status"]) == "pass" for item in checks))

    def test_evaluate_iteration_signoff_pass(self) -> None:
        checks = [
            {"check_id": "A", "status": "pass", "evidence": "ok"},
            {"check_id": "B", "status": "pass", "evidence": "ok"},
        ]
        result = evaluate_iteration_signoff(
            checks=checks,
            manifest_summary={"manifest_status": "ready"},
            handover_summary={"handover_status": "ready", "start_decision": "go"},
        )
        self.assertEqual(result["signoff_status"], "pass")
        self.assertEqual(result["blocked_check_count"], 0)

    def test_generate_v1_1_iteration_signoff_decision_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            manifest = temp_dir / "manifest.summary.json"
            handover = temp_dir / "handover.summary.json"
            matrix = temp_dir / "matrix.summary.json"

            manifest.write_text(json.dumps({"manifest_status": "ready"}) + "\n", encoding="utf-8")
            handover.write_text(
                json.dumps({"handover_status": "ready", "start_decision": "go", "blocked_action_count": 0}) + "\n",
                encoding="utf-8",
            )
            matrix.write_text(json.dumps({"matrix_status": "ready"}) + "\n", encoding="utf-8")

            markdown = temp_dir / "signoff.md"
            summary = temp_dir / "signoff.summary.json"
            output = generate_v1_1_iteration_signoff_decision(
                version_label="stage10-step5-part10",
                manifest_summary_json=manifest,
                handover_summary_json=handover,
                owner_matrix_summary_json=matrix,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("signoff_status"), "pass")
            self.assertEqual(payload.get("approval_scope"), "v1.1_iteration_execution")
            self.assertEqual(payload.get("blocked_check_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_iteration_signoff_markdown(
            version_label="stage10-step5-part10",
            generated_at_utc="2026-02-25T21:40:00Z",
            manifest_summary_path=Path("manifest.json"),
            handover_summary_path=Path("handover.json"),
            owner_matrix_summary_path=Path("matrix.json"),
            signoff_result={
                "signoff_status": "pass",
                "approval_scope": "v1.1_iteration_execution",
                "manifest_status": "ready",
                "handover_status": "ready",
                "start_decision": "go",
                "check_count": 5,
                "passed_check_count": 5,
                "blocked_check_count": 0,
                "blocker_count": 0,
                "blockers": [],
            },
            checks=[
                {"check_id": "A", "title": "t", "status": "pass", "evidence": "ok"},
            ],
        )
        self.assertIn("## Decision", content)
        self.assertIn("## Check Table", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

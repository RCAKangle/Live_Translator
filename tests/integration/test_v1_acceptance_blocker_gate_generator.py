import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_blocker_gate import (
    build_blocker_gate_markdown,
    evaluate_blocker_gate,
    generate_blocker_gate_report,
)


class V1AcceptanceBlockerGateGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_blocker_gate_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_blocker_gate_pass_when_counts_match_and_all_ready(self) -> None:
        checklist_summary = {"total_item_count": 9}
        coverage_summary = {
            "total_item_count": 9,
            "ready_item_count": 9,
            "missing_evidence_count": 0,
            "rows": [{"item_id": "core_1", "item": "A", "status": "ready"}],
        }
        result = evaluate_blocker_gate(
            checklist_summary=checklist_summary,
            coverage_summary=coverage_summary,
        )
        self.assertEqual(result["gate_status"], "pass")
        self.assertEqual(result["missing_evidence_count"], 0)
        self.assertEqual(result["blocker_count"], 0)

    def test_generate_blocker_gate_report_writes_markdown_and_summary(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            checklist_summary_path = temp_dir / "checklist.summary.json"
            coverage_summary_path = temp_dir / "coverage.summary.json"
            markdown_path = temp_dir / "blocker_gate.md"
            summary_path = temp_dir / "blocker_gate.summary.json"

            checklist_summary_path.write_text(
                json.dumps({"total_item_count": 9}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            coverage_summary_path.write_text(
                json.dumps(
                    {
                        "total_item_count": 9,
                        "ready_item_count": 8,
                        "missing_evidence_count": 1,
                        "rows": [
                            {
                                "item_id": "core_2",
                                "item": "Original and translated texts are updated in real time.",
                                "status": "missing_evidence",
                            }
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            output = generate_blocker_gate_report(
                version_label="stage10-step1-part3",
                checklist_summary_json=checklist_summary_path,
                coverage_summary_json=coverage_summary_path,
                output_file=markdown_path,
                summary_json_file=summary_path,
            )

            self.assertTrue(output.exists())
            self.assertTrue(summary_path.exists())

            markdown = output.read_text(encoding="utf-8")
            self.assertIn("V1 Acceptance Blocker Gate Report", markdown)
            self.assertIn("stage10-step1-part3", markdown)
            self.assertIn("blocked", markdown)

            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary.get("gate_status"), "blocked")
            self.assertEqual(summary.get("missing_evidence_count"), 1)
            self.assertEqual(summary.get("blocker_count"), 1)
            self.assertIsInstance(summary.get("blocker_items"), list)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_blocker_gate_markdown_contains_sections(self) -> None:
        content = build_blocker_gate_markdown(
            version_label="stage10-step1-part3",
            generated_at_utc="2026-02-25T14:00:00Z",
            checklist_summary_path=Path("dev_artifacts/acceptance/checklist.summary.json"),
            coverage_summary_path=Path("dev_artifacts/acceptance/coverage.summary.json"),
            gate_result={
                "gate_status": "pass",
                "expected_total_item_count": 9,
                "coverage_total_item_count": 9,
                "ready_item_count": 9,
                "missing_evidence_count": 0,
                "blocker_count": 0,
                "blocker_reasons": [],
                "blocker_items": [],
            },
        )
        self.assertIn("# V1 Acceptance Blocker Gate Report", content)
        self.assertIn("## Gate Result", content)
        self.assertIn("## Blocker Reasons", content)
        self.assertIn("## Blocker Items", content)


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_delivery_sequence import (
    build_delivery_phases,
    build_v1_1_delivery_sequence_markdown,
    evaluate_delivery_sequence,
    generate_v1_1_delivery_sequence,
)


class V11DeliverySequenceGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_delivery_sequence_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_delivery_phases_from_milestones(self) -> None:
        milestone_summary = {
            "milestones": [
                {"milestone_id": "M1", "item_count": 1, "item_ids": ["A"]},
                {"milestone_id": "M2", "item_count": 1, "item_ids": ["B"]},
                {"milestone_id": "M3", "item_count": 1, "item_ids": ["C"]},
            ]
        }
        phases = build_delivery_phases(milestone_summary=milestone_summary, risk_summary={"high_risk_count": 1})
        self.assertEqual(len(phases), 3)
        self.assertEqual(phases[0]["milestone_id"], "M1")
        self.assertEqual(phases[1]["depends_on"], ["PHASE_1"])

    def test_evaluate_delivery_sequence_ready(self) -> None:
        result = evaluate_delivery_sequence(
            milestone_summary={"plan_status": "ready"},
            risk_summary={"register_status": "ready", "high_risk_count": 1},
            phases=[{"item_count": 1}, {"item_count": 1}],
        )
        self.assertEqual(result["sequence_status"], "ready")
        self.assertEqual(result["phase_count"], 2)

    def test_generate_v1_1_delivery_sequence_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            milestone = temp_dir / "milestone.summary.json"
            risk = temp_dir / "risk.summary.json"
            milestone.write_text(
                json.dumps(
                    {
                        "plan_status": "ready",
                        "milestones": [
                            {"milestone_id": "M1", "item_count": 1, "item_ids": ["A"]},
                            {"milestone_id": "M2", "item_count": 1, "item_ids": ["B"]},
                            {"milestone_id": "M3", "item_count": 1, "item_ids": ["C"]},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            risk.write_text(json.dumps({"register_status": "ready", "high_risk_count": 2}) + "\n", encoding="utf-8")

            markdown = temp_dir / "sequence.md"
            summary = temp_dir / "sequence.summary.json"
            output = generate_v1_1_delivery_sequence(
                version_label="stage10-step5-part4",
                milestone_summary_json=milestone,
                risk_summary_json=risk,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1.1 Delivery Sequence", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("sequence_status"), "ready")
            self.assertEqual(payload.get("phase_count"), 3)
            self.assertEqual(len(payload.get("phases", [])), 3)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_v1_1_delivery_sequence_markdown_contains_sections(self) -> None:
        content = build_v1_1_delivery_sequence_markdown(
            version_label="stage10-step5-part4",
            generated_at_utc="2026-02-25T20:30:00Z",
            milestone_summary_path=Path("milestone.json"),
            risk_summary_path=Path("risk.json"),
            sequence_result={
                "sequence_status": "ready",
                "plan_status": "ready",
                "register_status": "ready",
                "phase_count": 3,
                "non_empty_phase_count": 3,
                "high_risk_count": 1,
                "blocker_count": 0,
                "blockers": [],
            },
            phases=[
                {
                    "phase_id": "PHASE_1",
                    "title": "t",
                    "milestone_id": "M1",
                    "item_count": 1,
                    "item_ids": ["A"],
                    "depends_on": [],
                    "phase_gate": {"requires_previous_phases_passed": False, "requires_high_risk_review": True},
                }
            ],
        )
        self.assertIn("## Sequence Readiness", content)
        self.assertIn("## Phase Table", content)
        self.assertIn("## Phase Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

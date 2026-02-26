import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_kickoff_checklist import (
    build_kickoff_checklist,
    build_v1_1_kickoff_checklist_markdown,
    evaluate_kickoff_status,
    generate_v1_1_kickoff_checklist,
)


class V11KickoffChecklistGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_kickoff_checklist_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_kickoff_checklist_ready(self) -> None:
        checklist = build_kickoff_checklist(
            sequence_summary={
                "sequence_status": "ready",
                "blocker_count": 0,
                "phase_count": 3,
                "non_empty_phase_count": 3,
                "phases": [
                    {"phase_id": "PHASE_1", "depends_on": []},
                    {"phase_id": "PHASE_2", "depends_on": ["PHASE_1"]},
                    {"phase_id": "PHASE_3", "depends_on": ["PHASE_1"]},
                ],
            },
            risk_summary={
                "register_status": "ready",
                "total_risk_count": 4,
                "high_risk_count": 2,
                "mitigation_missing_count": 0,
                "owner_missing_count": 0,
            },
        )
        self.assertEqual(len(checklist), 5)
        self.assertTrue(all(str(item["status"]) == "pass" for item in checklist))

    def test_evaluate_kickoff_status_blocked_when_dependency_missing(self) -> None:
        checklist = build_kickoff_checklist(
            sequence_summary={
                "sequence_status": "ready",
                "blocker_count": 0,
                "phase_count": 2,
                "non_empty_phase_count": 2,
                "phases": [
                    {"phase_id": "PHASE_1", "depends_on": []},
                    {"phase_id": "PHASE_2", "depends_on": ["PHASE_X"]},
                ],
            },
            risk_summary={
                "register_status": "ready",
                "total_risk_count": 1,
                "high_risk_count": 1,
                "mitigation_missing_count": 0,
                "owner_missing_count": 0,
            },
        )
        result = evaluate_kickoff_status(
            sequence_summary={"sequence_status": "ready"},
            risk_summary={"register_status": "ready", "high_risk_count": 1},
            checklist_items=checklist,
        )
        self.assertEqual(result["kickoff_status"], "blocked")
        self.assertEqual(result["failed_item_count"], 1)
        self.assertEqual(result["blocker_count"], 1)

    def test_generate_v1_1_kickoff_checklist_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            sequence = temp_dir / "sequence.summary.json"
            risk = temp_dir / "risk.summary.json"
            sequence.write_text(
                json.dumps(
                    {
                        "sequence_status": "ready",
                        "blocker_count": 0,
                        "phase_count": 3,
                        "non_empty_phase_count": 3,
                        "phases": [
                            {"phase_id": "PHASE_1", "depends_on": []},
                            {"phase_id": "PHASE_2", "depends_on": ["PHASE_1"]},
                            {"phase_id": "PHASE_3", "depends_on": ["PHASE_1"]},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            risk.write_text(
                json.dumps(
                    {
                        "register_status": "ready",
                        "total_risk_count": 4,
                        "high_risk_count": 2,
                        "mitigation_missing_count": 0,
                        "owner_missing_count": 0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "kickoff.md"
            summary = temp_dir / "kickoff.summary.json"
            output = generate_v1_1_kickoff_checklist(
                version_label="stage10-step5-part5",
                sequence_summary_json=sequence,
                risk_summary_json=risk,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1.1 Kickoff Checklist", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("kickoff_status"), "ready")
            self.assertEqual(payload.get("checklist_item_count"), 5)
            self.assertEqual(payload.get("failed_item_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_markdown_contains_sections(self) -> None:
        content = build_v1_1_kickoff_checklist_markdown(
            version_label="stage10-step5-part5",
            generated_at_utc="2026-02-25T20:45:00Z",
            sequence_summary_path=Path("sequence.json"),
            risk_summary_path=Path("risk.json"),
            checklist_result={
                "kickoff_status": "ready",
                "sequence_status": "ready",
                "register_status": "ready",
                "checklist_item_count": 5,
                "passed_item_count": 5,
                "failed_item_count": 0,
                "high_risk_count": 1,
                "blocker_count": 0,
                "blockers": [],
            },
            checklist_items=[
                {
                    "check_id": "KICKOFF_SEQUENCE_GATE",
                    "title": "t",
                    "owner": "pm",
                    "status": "pass",
                    "evidence": "ok",
                }
            ],
        )
        self.assertIn("## Kickoff Readiness", content)
        self.assertIn("## Checklist Table", content)
        self.assertIn("## Checklist Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

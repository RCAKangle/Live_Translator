import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_owner_action_matrix import (
    build_owner_actions,
    build_v1_1_owner_action_matrix_markdown,
    evaluate_owner_action_matrix,
    generate_v1_1_owner_action_matrix,
)


class V11OwnerActionMatrixGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_owner_action_matrix_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_owner_actions_contains_track_and_risk_actions(self) -> None:
        actions = build_owner_actions(
            execution_brief_summary={
                "tracks": [
                    {"track_id": "PHASE_1", "title": "a", "milestone_id": "M1", "item_count": 1, "track_status": "scheduled"},
                ]
            },
            risk_summary={
                "risk_items": [
                    {"risk_id": "RISK_1", "title": "r", "owner": "qa", "mitigation": "m", "level": "high"},
                ]
            },
        )
        self.assertEqual(len(actions), 2)
        self.assertTrue(any(str(item["category"]) == "delivery" for item in actions))
        self.assertTrue(any(str(item["category"]) == "risk_mitigation" for item in actions))

    def test_evaluate_owner_action_matrix_ready(self) -> None:
        result = evaluate_owner_action_matrix(
            execution_brief_summary={"start_decision": "go"},
            risk_summary={"register_status": "ready"},
            actions=[
                {"status": "ready", "owner": "audio"},
                {"status": "ready", "owner": "export"},
                {"status": "ready", "owner": "asr_local"},
            ],
        )
        self.assertEqual(result["matrix_status"], "ready")
        self.assertEqual(result["blocker_count"], 0)

    def test_generate_v1_1_owner_action_matrix_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            brief = temp_dir / "brief.summary.json"
            risk = temp_dir / "risk.summary.json"
            brief.write_text(
                json.dumps(
                    {
                        "start_decision": "go",
                        "tracks": [
                            {"track_id": "PHASE_1", "title": "a", "milestone_id": "M1", "item_count": 1, "track_status": "scheduled"},
                            {"track_id": "PHASE_2", "title": "b", "milestone_id": "M2", "item_count": 1, "track_status": "scheduled"},
                            {"track_id": "PHASE_3", "title": "c", "milestone_id": "M3", "item_count": 1, "track_status": "scheduled"},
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
                        "risk_items": [
                            {"risk_id": "R1", "title": "r1", "owner": "audio", "mitigation": "m1", "level": "high"},
                            {"risk_id": "R2", "title": "r2", "owner": "qa", "mitigation": "m2", "level": "medium"},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "matrix.md"
            summary = temp_dir / "matrix.summary.json"
            output = generate_v1_1_owner_action_matrix(
                version_label="stage10-step5-part7",
                execution_brief_summary_json=brief,
                risk_summary_json=risk,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("matrix_status"), "ready")
            self.assertEqual(payload.get("start_decision"), "go")
            self.assertEqual(payload.get("register_status"), "ready")
            self.assertGreaterEqual(int(payload.get("total_action_count", 0)), 5)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_owner_action_matrix_markdown(
            version_label="stage10-step5-part7",
            generated_at_utc="2026-02-25T21:10:00Z",
            execution_brief_summary_path=Path("brief.json"),
            risk_summary_path=Path("risk.json"),
            matrix_result={
                "matrix_status": "ready",
                "start_decision": "go",
                "register_status": "ready",
                "total_action_count": 1,
                "ready_action_count": 1,
                "blocked_action_count": 0,
                "owner_count": 1,
                "owners": ["audio"],
                "blocker_count": 0,
                "blockers": [],
            },
            actions=[
                {
                    "action_id": "ACTION_TRACK_PHASE_1",
                    "category": "delivery",
                    "title": "a",
                    "owner": "audio",
                    "status": "ready",
                    "evidence": "ok",
                    "depends_on": [],
                }
            ],
        )
        self.assertIn("## Matrix Readiness", content)
        self.assertIn("## Action Table", content)
        self.assertIn("## Action Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

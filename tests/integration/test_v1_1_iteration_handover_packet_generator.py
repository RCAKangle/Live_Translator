import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_iteration_handover_packet import (
    build_handover_actions,
    build_v1_1_iteration_handover_packet_markdown,
    evaluate_iteration_handover_packet,
    generate_v1_1_iteration_handover_packet,
)


class V11IterationHandoverPacketGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_iteration_handover_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_handover_actions_contains_tracks_and_matrix_actions(self) -> None:
        actions = build_handover_actions(
            execution_brief_summary={
                "tracks": [
                    {"track_id": "PHASE_1", "title": "a", "item_count": 1, "milestone_id": "M1"},
                ]
            },
            owner_matrix_summary={
                "actions": [
                    {"action_id": "ACTION_1", "title": "r", "owner": "qa", "status": "ready"},
                ]
            },
        )
        self.assertEqual(len(actions), 2)
        self.assertTrue(any(str(item["action_id"]).startswith("HANDOVER_PHASE_") for item in actions))
        self.assertTrue(any(str(item["action_id"]).startswith("HANDOVER_ACTION_") for item in actions))

    def test_evaluate_iteration_handover_packet_ready(self) -> None:
        result = evaluate_iteration_handover_packet(
            manifest_summary={"manifest_status": "ready"},
            execution_brief_summary={"start_decision": "go"},
            owner_matrix_summary={"matrix_status": "ready"},
            actions=[{"status": "ready"}, {"status": "ready"}],
        )
        self.assertEqual(result["handover_status"], "ready")
        self.assertEqual(result["blocker_count"], 0)

    def test_generate_v1_1_iteration_handover_packet_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            manifest = temp_dir / "manifest.summary.json"
            brief = temp_dir / "brief.summary.json"
            matrix = temp_dir / "matrix.summary.json"
            manifest.write_text(json.dumps({"manifest_status": "ready"}) + "\n", encoding="utf-8")
            brief.write_text(
                json.dumps(
                    {
                        "start_decision": "go",
                        "tracks": [
                            {"track_id": "PHASE_1", "title": "a", "item_count": 1, "milestone_id": "M1"},
                            {"track_id": "PHASE_2", "title": "b", "item_count": 1, "milestone_id": "M2"},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            matrix.write_text(
                json.dumps(
                    {
                        "matrix_status": "ready",
                        "actions": [
                            {"action_id": "ACTION_A", "title": "ra", "owner": "audio", "status": "ready"},
                            {"action_id": "ACTION_B", "title": "rb", "owner": "qa", "status": "ready"},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "handover.md"
            summary = temp_dir / "handover.summary.json"
            output = generate_v1_1_iteration_handover_packet(
                version_label="stage10-step5-part9",
                manifest_summary_json=manifest,
                execution_brief_summary_json=brief,
                owner_matrix_summary_json=matrix,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("handover_status"), "ready")
            self.assertGreaterEqual(int(payload.get("total_action_count", 0)), 4)
            self.assertEqual(payload.get("blocked_action_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_iteration_handover_packet_markdown(
            version_label="stage10-step5-part9",
            generated_at_utc="2026-02-25T21:30:00Z",
            manifest_summary_path=Path("manifest.json"),
            execution_brief_summary_path=Path("brief.json"),
            owner_matrix_summary_path=Path("matrix.json"),
            handover_result={
                "handover_status": "ready",
                "manifest_status": "ready",
                "start_decision": "go",
                "matrix_status": "ready",
                "total_action_count": 1,
                "ready_action_count": 1,
                "blocked_action_count": 0,
                "blocker_count": 0,
                "blockers": [],
            },
            actions=[
                {
                    "action_id": "HANDOVER_PHASE_1",
                    "title": "a",
                    "owner_hint": "M1",
                    "item_count": 1,
                    "status": "ready",
                }
            ],
        )
        self.assertIn("## Handover Readiness", content)
        self.assertIn("## Action Handover Table", content)
        self.assertIn("## Execution Commands", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

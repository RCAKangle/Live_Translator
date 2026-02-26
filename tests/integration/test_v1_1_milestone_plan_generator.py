import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_milestone_plan import (
    build_milestones,
    build_v1_1_milestone_plan_markdown,
    evaluate_milestone_plan,
    generate_v1_1_milestone_plan,
)


class V11MilestonePlanGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_milestone_plan_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_milestones_maps_items(self) -> None:
        items = [
            {"item_id": "V1_1_AUDIO_SOURCE_ROUTING"},
            {"item_id": "V1_1_EXPORT_SRT_JSON"},
            {"item_id": "V1_1_LOCAL_ASR_ENHANCEMENT"},
        ]
        milestones = build_milestones(items)
        self.assertEqual(len(milestones), 3)
        self.assertEqual(milestones[0]["item_count"], 1)
        self.assertEqual(milestones[1]["item_count"], 1)
        self.assertEqual(milestones[2]["item_count"], 1)

    def test_evaluate_milestone_plan_ready(self) -> None:
        result = evaluate_milestone_plan(
            backlog_summary={"backlog_status": "ready", "total_item_count": 3},
            milestones=[
                {"item_count": 1},
                {"item_count": 1},
                {"item_count": 1},
            ],
        )
        self.assertEqual(result["plan_status"], "ready")
        self.assertEqual(result["planned_item_count"], 3)

    def test_generate_v1_1_milestone_plan_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            backlog_summary = temp_dir / "backlog.summary.json"
            backlog_summary.write_text(
                json.dumps(
                    {
                        "backlog_status": "ready",
                        "total_item_count": 3,
                        "backlog_items": [
                            {"item_id": "V1_1_AUDIO_SOURCE_ROUTING"},
                            {"item_id": "V1_1_EXPORT_SRT_JSON"},
                            {"item_id": "V1_1_LOCAL_ASR_ENHANCEMENT"},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            markdown = temp_dir / "milestone.md"
            summary = temp_dir / "milestone.summary.json"
            output = generate_v1_1_milestone_plan(
                version_label="stage10-step5-part2",
                backlog_summary_json=backlog_summary,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1.1 Milestone Plan", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("plan_status"), "ready")
            self.assertEqual(payload.get("planned_item_count"), 3)
            self.assertEqual(payload.get("milestone_count"), 3)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_v1_1_milestone_plan_markdown_contains_sections(self) -> None:
        content = build_v1_1_milestone_plan_markdown(
            version_label="stage10-step5-part2",
            generated_at_utc="2026-02-25T19:50:00Z",
            backlog_summary_path=Path("backlog.json"),
            milestones=[{"milestone_id": "M1", "name": "x", "target_sprint": "Sprint 1", "item_count": 1, "item_ids": ["A"], "exit_criteria": ["E"]}],
            plan_result={
                "plan_status": "ready",
                "backlog_status": "ready",
                "total_item_count": 1,
                "planned_item_count": 1,
                "milestone_count": 1,
                "non_empty_milestone_count": 1,
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Plan Readiness", content)
        self.assertIn("## Milestone Table", content)
        self.assertIn("## Milestone Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

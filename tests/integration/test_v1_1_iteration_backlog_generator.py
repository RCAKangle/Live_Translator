import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_iteration_backlog import (
    build_v1_1_backlog_markdown,
    evaluate_backlog_status,
    generate_v1_1_iteration_backlog,
)


class V11IterationBacklogGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_iteration_backlog_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_backlog_status_ready(self) -> None:
        result = evaluate_backlog_status(
            handover_summary={"handover_status": "pass", "ready_for_distribution": True},
            acceptance_summary={"acceptance_status": "pass"},
            backlog_items=[{"priority": "P0"}, {"priority": "P1"}],
        )
        self.assertEqual(result["backlog_status"], "ready")
        self.assertEqual(result["total_item_count"], 2)
        self.assertEqual(result["counts_by_priority"]["P0"], 1)

    def test_generate_v1_1_iteration_backlog_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            handover = temp_dir / "handover.summary.json"
            acceptance = temp_dir / "acceptance.summary.json"
            handover.write_text(
                json.dumps({"handover_status": "pass", "ready_for_distribution": True}, ensure_ascii=False, indent=2)
                + "\n",
                encoding="utf-8",
            )
            acceptance.write_text(
                json.dumps({"acceptance_status": "pass"}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            markdown = temp_dir / "V1_1_backlog.md"
            summary = temp_dir / "V1_1_backlog.summary.json"
            output = generate_v1_1_iteration_backlog(
                version_label="stage10-step5-part1",
                handover_summary_json=handover,
                acceptance_summary_json=acceptance,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())

            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1.1 Iteration Backlog", content)
            self.assertIn("V1_1_AUDIO_SOURCE_ROUTING", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("backlog_status"), "ready")
            self.assertEqual(payload.get("total_item_count"), 3)
            self.assertIsInstance(payload.get("backlog_items"), list)
            self.assertEqual(len(payload.get("backlog_items")), 3)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_v1_1_backlog_markdown_contains_sections(self) -> None:
        content = build_v1_1_backlog_markdown(
            version_label="stage10-step5-part1",
            generated_at_utc="2026-02-25T19:30:00Z",
            handover_summary_path=Path("handover.json"),
            acceptance_summary_path=Path("acceptance.json"),
            backlog_items=[
                {
                    "item_id": "A",
                    "title": "t",
                    "priority": "P0",
                    "effort": "M",
                    "status": "proposed",
                    "target_version": "v1.1",
                    "rationale": "r",
                    "acceptance_criteria": ["c1"],
                }
            ],
            backlog_result={
                "backlog_status": "ready",
                "handover_status": "pass",
                "ready_for_distribution": True,
                "acceptance_status": "pass",
                "total_item_count": 1,
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Backlog Readiness", content)
        self.assertIn("## Backlog Table", content)
        self.assertIn("## Item Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_execution_brief import (
    build_execution_tracks,
    build_v1_1_execution_brief_markdown,
    evaluate_execution_brief,
    generate_v1_1_execution_brief,
)


class V11ExecutionBriefGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_execution_brief_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_execution_tracks_from_sequence(self) -> None:
        tracks = build_execution_tracks(
            sequence_summary={
                "phases": [
                    {"phase_id": "PHASE_1", "title": "a", "milestone_id": "M1", "item_count": 1, "depends_on": []},
                    {"phase_id": "PHASE_2", "title": "b", "milestone_id": "M2", "item_count": 0, "depends_on": ["PHASE_1"]},
                ]
            }
        )
        self.assertEqual(len(tracks), 2)
        self.assertEqual(tracks[0]["track_status"], "scheduled")
        self.assertEqual(tracks[1]["track_status"], "empty")

    def test_evaluate_execution_brief_go(self) -> None:
        result = evaluate_execution_brief(
            kickoff_summary={
                "kickoff_status": "ready",
                "checklist_item_count": 5,
                "passed_item_count": 5,
                "high_risk_count": 2,
            },
            sequence_summary={"sequence_status": "ready"},
            tracks=[{"item_count": 1, "track_status": "scheduled"}],
        )
        self.assertEqual(result["start_decision"], "go")
        self.assertEqual(result["blocker_count"], 0)

    def test_generate_v1_1_execution_brief_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            kickoff = temp_dir / "kickoff.summary.json"
            sequence = temp_dir / "sequence.summary.json"
            kickoff.write_text(
                json.dumps(
                    {
                        "kickoff_status": "ready",
                        "checklist_item_count": 5,
                        "passed_item_count": 5,
                        "high_risk_count": 2,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            sequence.write_text(
                json.dumps(
                    {
                        "sequence_status": "ready",
                        "phases": [
                            {"phase_id": "PHASE_1", "title": "a", "milestone_id": "M1", "item_count": 1, "depends_on": []},
                            {"phase_id": "PHASE_2", "title": "b", "milestone_id": "M2", "item_count": 1, "depends_on": ["PHASE_1"]},
                            {"phase_id": "PHASE_3", "title": "c", "milestone_id": "M3", "item_count": 1, "depends_on": ["PHASE_1"]},
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "execution_brief.md"
            summary = temp_dir / "execution_brief.summary.json"
            output = generate_v1_1_execution_brief(
                version_label="stage10-step5-part6",
                kickoff_summary_json=kickoff,
                sequence_summary_json=sequence,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1.1 Execution Brief", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("start_decision"), "go")
            self.assertEqual(payload.get("track_count"), 3)
            self.assertEqual(payload.get("blocker_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_execution_brief_markdown(
            version_label="stage10-step5-part6",
            generated_at_utc="2026-02-25T21:00:00Z",
            kickoff_summary_path=Path("kickoff.json"),
            sequence_summary_path=Path("sequence.json"),
            brief_result={
                "start_decision": "go",
                "kickoff_status": "ready",
                "sequence_status": "ready",
                "track_count": 1,
                "empty_track_count": 0,
                "total_planned_item_count": 1,
                "checklist_item_count": 5,
                "passed_item_count": 5,
                "high_risk_count": 1,
                "blocker_count": 0,
                "blockers": [],
            },
            tracks=[
                {
                    "track_id": "PHASE_1",
                    "title": "a",
                    "milestone_id": "M1",
                    "item_count": 1,
                    "depends_on": [],
                    "track_status": "scheduled",
                }
            ],
        )
        self.assertIn("## Start Decision", content)
        self.assertIn("## Execution Track Table", content)
        self.assertIn("## Execution Track Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

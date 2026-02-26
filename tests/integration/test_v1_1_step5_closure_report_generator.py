import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_step5_closure_report import (
    build_v1_1_step5_closure_markdown,
    collect_step5_result_dirs,
    evaluate_step5_closure,
    generate_v1_1_step5_closure_report,
)


class V11Step5ClosureReportGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_step5_closure_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_collect_step5_result_dirs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            results_root = temp_dir / "results"
            results_root.mkdir(parents=True, exist_ok=True)
            for part in (1, 2, 3):
                (results_root / f"stage10_step5_part{part}").mkdir(parents=True, exist_ok=True)

            inventory = collect_step5_result_dirs(results_root=results_root, expected_part_count=4)
            self.assertEqual(inventory.get("found_part_numbers"), [1, 2, 3])
            self.assertEqual(inventory.get("missing_part_numbers"), [4])
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_evaluate_step5_closure_ready(self) -> None:
        result = evaluate_step5_closure(
            signoff_summary={"signoff_status": "pass"},
            cleanup_summary={"cleanup_status": "ready"},
            result_inventory={"found_part_numbers": list(range(1, 12)), "missing_part_numbers": []},
            expected_part_count=11,
        )
        self.assertEqual(result.get("closure_status"), "ready")
        self.assertEqual(result.get("stage5_status_recommendation"), "completed")

    def test_generate_v1_1_step5_closure_report_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            signoff = temp_dir / "signoff.summary.json"
            cleanup = temp_dir / "cleanup.summary.json"
            results_root = temp_dir / "results"
            results_root.mkdir(parents=True, exist_ok=True)
            for part in range(1, 12):
                (results_root / f"stage10_step5_part{part}").mkdir(parents=True, exist_ok=True)

            signoff.write_text(json.dumps({"signoff_status": "pass"}) + "\n", encoding="utf-8")
            cleanup.write_text(json.dumps({"cleanup_status": "ready"}) + "\n", encoding="utf-8")

            markdown = temp_dir / "closure.md"
            summary = temp_dir / "closure.summary.json"
            output = generate_v1_1_step5_closure_report(
                version_label="stage10-step5-part12",
                signoff_summary_json=signoff,
                cleanup_summary_json=cleanup,
                output_file=markdown,
                expected_part_count=11,
                results_root=results_root,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("closure_status"), "ready")
            self.assertEqual(payload.get("completed_part_count"), 11)
            self.assertEqual(payload.get("missing_part_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_step5_closure_markdown(
            version_label="stage10-step5-part12",
            generated_at_utc="2026-02-25T22:10:00Z",
            signoff_summary_path=Path("signoff.json"),
            cleanup_summary_path=Path("cleanup.json"),
            closure_result={
                "closure_status": "ready",
                "stage5_status_recommendation": "completed",
                "signoff_status": "pass",
                "cleanup_status": "ready",
                "expected_part_count": 11,
                "completed_part_count": 11,
                "missing_part_count": 0,
                "blocker_count": 0,
                "blockers": [],
            },
            result_inventory={
                "result_root": "r",
                "found_result_dirs": ["a"],
                "missing_part_numbers": [],
            },
        )
        self.assertIn("## Closure Decision", content)
        self.assertIn("## Found Result Dirs", content)
        self.assertIn("## Missing Parts", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

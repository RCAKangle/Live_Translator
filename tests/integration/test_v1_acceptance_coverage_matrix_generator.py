import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_coverage_matrix import (
    build_coverage_matrix_markdown,
    generate_coverage_matrix,
)


class V1AcceptanceCoverageMatrixGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_coverage_matrix_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_coverage_matrix_contains_required_sections(self) -> None:
        rows = [
            {
                "group": "core",
                "item_id": "core_1",
                "item": "System audio can be captured continuously.",
                "auto_refs": ["tests/backend/test_wasapi_loopback.py"],
                "manual_refs": ["dev_artifacts/manual_tests/stage8_real_chain_verify.ps1"],
                "status": "ready",
            }
        ]
        content = build_coverage_matrix_markdown(
            version_label="stage10-step1-part2",
            generated_at_utc="2026-02-25T13:30:00Z",
            rows=rows,
        )
        self.assertIn("# V1 Acceptance Coverage Matrix", content)
        self.assertIn("## Core Capabilities", content)
        self.assertIn("## App Shape", content)
        self.assertIn("core_1", content)
        self.assertIn("ready", content)

    def test_generate_coverage_matrix_writes_markdown_and_summary(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            markdown_path = temp_dir / "V1_acceptance_coverage_matrix_test.md"
            summary_path = temp_dir / "V1_acceptance_coverage_matrix_test.summary.json"
            output = generate_coverage_matrix(
                version_label="stage10-step1-part2",
                output_file=markdown_path,
                summary_json_file=summary_path,
            )

            self.assertTrue(output.exists())
            self.assertTrue(summary_path.exists())

            markdown = output.read_text(encoding="utf-8")
            self.assertIn("stage10-step1-part2", markdown)
            self.assertIn("## Core Capabilities", markdown)

            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary.get("version_label"), "stage10-step1-part2")
            self.assertEqual(summary.get("total_item_count"), 9)
            self.assertIsInstance(summary.get("ready_item_count"), int)
            self.assertIsInstance(summary.get("missing_evidence_count"), int)
            self.assertIsInstance(summary.get("rows"), list)
            self.assertEqual(len(summary.get("rows")), 9)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

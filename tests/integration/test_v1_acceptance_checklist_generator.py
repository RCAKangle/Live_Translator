import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_checklist import (
    build_acceptance_checklist_markdown,
    generate_acceptance_checklist,
)


class V1AcceptanceChecklistGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_checklist_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_acceptance_checklist_contains_required_sections(self) -> None:
        content = build_acceptance_checklist_markdown(
            version_label="stage10-step1-part1",
            generated_at_utc="2026-02-25T13:00:00Z",
            requirements_file=Path("Context/实时翻译器需求文档.md"),
        )
        self.assertIn("# V1 Core Acceptance Checklist", content)
        self.assertIn("## Core Capabilities (Requirement Section 9)", content)
        self.assertIn("## App Shape (Requirement Section 12.6)", content)
        self.assertIn("## Evidence Notes", content)
        self.assertIn("extracting the package", content)

    def test_generate_acceptance_checklist_writes_markdown_and_summary(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            markdown_path = temp_dir / "V1_acceptance_checklist_test.md"
            summary_path = temp_dir / "V1_acceptance_checklist_test.summary.json"
            output = generate_acceptance_checklist(
                version_label="stage10-step1-part1",
                output_file=markdown_path,
                summary_json_file=summary_path,
            )

            self.assertTrue(output.exists())
            self.assertTrue(summary_path.exists())

            markdown = output.read_text(encoding="utf-8")
            self.assertIn("stage10-step1-part1", markdown)
            self.assertIn("Core Capabilities (Requirement Section 9)", markdown)

            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary.get("version_label"), "stage10-step1-part1")
            self.assertEqual(summary.get("core_capability_item_count"), 5)
            self.assertEqual(summary.get("app_shape_item_count"), 4)
            self.assertEqual(summary.get("total_item_count"), 9)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

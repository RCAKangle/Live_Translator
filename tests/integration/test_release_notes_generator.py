import shutil
import unittest
import json
from pathlib import Path
from uuid import uuid4

from scripts.generate_release_notes import build_release_notes_markdown, generate_release_notes


class ReleaseNotesGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"release_notes_generator_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_build_release_notes_contains_required_sections(self) -> None:
        text = build_release_notes_markdown(
            version="v-test",
            release_date_utc="2026-02-25T12:00:00Z",
            release_dir=Path("D:/repo/dev_artifacts/releases/LiveTranslator_windows_x64_vtest"),
            manifest={
                "platform": "windows-x64",
                "entrypoint": "LiveTranslator.exe",
                "launchers": ["Start-LiveTranslator.ps1", "Start-LiveTranslator.cmd"],
            },
            stage9_reports=["dev_artifacts/manual_tests/results/stage9_step3_part5/report.json"],
            stage9_scripts=["dev_artifacts/manual_tests/stage9_step4_part1.ps1"],
        )
        self.assertIn("## Version Info", text)
        self.assertIn("## Changelog", text)
        self.assertIn("## Known Issues", text)
        self.assertIn("## Troubleshooting", text)
        self.assertIn("## Quick Start", text)
        self.assertIn("## Blank-Machine Validation Checklist", text)
        self.assertIn("## Validation Script Index", text)
        self.assertIn("## Verification Evidence", text)
        self.assertIn("stage9_step4_part1.ps1", text)
        self.assertIn("v-test", text)

    def test_generate_release_notes_writes_markdown_file(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            output_path = temp_dir / "ReleaseNotes_test.md"
            target = generate_release_notes(
                version="v-stage9-step4-part1",
                output_file=output_path,
            )

            self.assertTrue(target.exists())
            content = target.read_text(encoding="utf-8")
            self.assertIn("v-stage9-step4-part1", content)
            self.assertIn("## Changelog", content)
            self.assertIn("Quick Setup API", content)
            self.assertIn("runtime/config/app_config.json", content)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_generate_release_notes_syncs_to_release_dir_and_writes_summary_json(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            release_dir = temp_dir / "LiveTranslator_windows_x64_vstage9-step4-part2"
            release_dir.mkdir(parents=True, exist_ok=True)
            (release_dir / "release_manifest.json").write_text(
                json.dumps(
                    {
                        "version": "v-stage9-step4-part2-manifest",
                        "platform": "windows-x64",
                        "entrypoint": "LiveTranslator.exe",
                        "launchers": ["Start-LiveTranslator.ps1", "Start-LiveTranslator.cmd"],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            output_path = temp_dir / "ReleaseNotes_stage9_step4_part2.md"
            summary_path = temp_dir / "ReleaseNotes_stage9_step4_part2.summary.json"
            target = generate_release_notes(
                version=None,
                output_file=output_path,
                release_dir=release_dir,
                summary_json_file=summary_path,
            )

            self.assertTrue(target.exists())
            self.assertTrue((release_dir / "RELEASE_NOTES.md").exists())
            self.assertTrue(summary_path.exists())

            content = target.read_text(encoding="utf-8")
            self.assertIn("v-stage9-step4-part2-manifest", content)
            self.assertIn("## Verification Evidence", content)

            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary.get("version"), "v-stage9-step4-part2-manifest")
            self.assertEqual(summary.get("release_manifest_found"), True)
            package_notes_path = str(summary.get("package_notes_path", ""))
            markdown_path = str(summary.get("markdown_path", ""))
            self.assertIn(release_dir.name, package_notes_path)
            self.assertTrue(package_notes_path.endswith("RELEASE_NOTES.md"))
            self.assertIn(output_path.name, markdown_path)
            self.assertIsInstance(summary.get("verification_report_count"), int)
            self.assertGreaterEqual(summary.get("verification_report_count"), 0)
            self.assertIsInstance(summary.get("manual_script_count"), int)
            self.assertGreaterEqual(summary.get("manual_script_count"), 0)
            self.assertIsInstance(summary.get("manual_scripts"), list)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

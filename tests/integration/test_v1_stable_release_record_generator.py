import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_stable_release_record import (
    build_stable_release_record_markdown,
    evaluate_stable_release_record,
    generate_v1_stable_release_record,
)


class V1StableReleaseRecordGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_stable_release_record_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_stable_release_record_pass(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            stable = temp_dir / "LiveTranslator_windows_x64_v1"
            stable.mkdir(parents=True, exist_ok=True)
            for name in ("LiveTranslator.exe", "Start-LiveTranslator.ps1", "Start-LiveTranslator.cmd", "release_manifest.json"):
                (stable / name).write_text("ok", encoding="utf-8")
            result = evaluate_stable_release_record(
                signoff_summary={"signoff_status": "pass", "release_ready": True},
                release_index_summary={
                    "index_status": "pass",
                    "stable_release_path": str(stable),
                    "rollback_candidate_count": 2,
                },
            )
            self.assertEqual(result["record_status"], "pass")
            self.assertEqual(result["required_file_missing_count"], 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_generate_v1_stable_release_record_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            stable = temp_dir / "LiveTranslator_windows_x64_v1"
            stable.mkdir(parents=True, exist_ok=True)
            for name in ("LiveTranslator.exe", "Start-LiveTranslator.ps1", "Start-LiveTranslator.cmd", "release_manifest.json"):
                (stable / name).write_text("ok", encoding="utf-8")

            signoff = temp_dir / "signoff.summary.json"
            index = temp_dir / "index.summary.json"
            signoff.write_text(json.dumps({"signoff_status": "pass", "release_ready": True}) + "\n", encoding="utf-8")
            index.write_text(
                json.dumps(
                    {"index_status": "pass", "stable_release_path": str(stable), "rollback_candidate_count": 1}
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "record.md"
            summary = temp_dir / "record.summary.json"
            output = generate_v1_stable_release_record(
                version_label="stage10-step4-part2",
                signoff_summary_json=signoff,
                release_index_summary_json=index,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Stable Release Record", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("record_status"), "pass")
            self.assertEqual(payload.get("required_file_missing_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_stable_release_record_markdown_contains_sections(self) -> None:
        content = build_stable_release_record_markdown(
            version_label="stage10-step4-part2",
            generated_at_utc="2026-02-25T18:20:00Z",
            signoff_summary_path=Path("dev_artifacts/acceptance/signoff.summary.json"),
            release_index_summary_path=Path("dev_artifacts/releases/release_index/index.summary.json"),
            record={
                "record_status": "pass",
                "signoff_status": "pass",
                "release_ready": True,
                "index_status": "pass",
                "stable_release_path": "x",
                "rollback_candidate_count": 1,
                "required_file_check_count": 4,
                "required_file_missing_count": 0,
                "required_file_checks": [],
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Record Result", content)
        self.assertIn("## Required File Checks", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

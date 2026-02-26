import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_release_integrity_manifest import (
    build_release_integrity_manifest_markdown,
    evaluate_integrity_manifest,
    generate_v1_release_integrity_manifest,
)


class V1ReleaseIntegrityManifestGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_release_integrity_manifest_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def _make_release(self, root: Path, name: str) -> Path:
        release = root / name
        release.mkdir(parents=True, exist_ok=True)
        for filename in ("LiveTranslator.exe", "Start-LiveTranslator.ps1", "Start-LiveTranslator.cmd", "release_manifest.json"):
            (release / filename).write_text(f"{name}:{filename}", encoding="utf-8")
        return release

    def test_evaluate_integrity_manifest_pass(self) -> None:
        result = evaluate_integrity_manifest(
            stable_record_summary={
                "record_status": "pass",
                "signoff_status": "pass",
                "index_status": "pass",
                "required_file_missing_count": 0,
                "stable_release_path": "x",
            },
            release_index_summary={"rollback_candidate_count": 1},
            entries=[
                {"release_type": "stable"},
                {"release_type": "stable"},
                {"release_type": "stable"},
                {"release_type": "stable"},
                {"release_type": "rollback"},
            ],
        )
        self.assertEqual(result["manifest_status"], "pass")
        self.assertEqual(result["stable_file_hash_count"], 4)

    def test_generate_v1_release_integrity_manifest_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            release_root = temp_dir / "releases"
            stable = self._make_release(release_root, "LiveTranslator_windows_x64_v1")
            rollback = self._make_release(release_root, "LiveTranslator_windows_x64_v0_9")

            stable_record_summary = temp_dir / "stable_record.summary.json"
            release_index_summary = temp_dir / "release_index.summary.json"
            stable_record_summary.write_text(
                json.dumps(
                    {
                        "record_status": "pass",
                        "signoff_status": "pass",
                        "index_status": "pass",
                        "required_file_missing_count": 0,
                        "stable_release_path": str(stable),
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            release_index_summary.write_text(
                json.dumps(
                    {
                        "rollback_candidate_count": 1,
                        "rollback_candidate_paths": [str(rollback)],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "integrity.md"
            summary = temp_dir / "integrity.summary.json"
            output = generate_v1_release_integrity_manifest(
                version_label="stage10-step4-part3",
                stable_record_summary_json=stable_record_summary,
                release_index_summary_json=release_index_summary,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Release Integrity Manifest", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("manifest_status"), "pass")
            self.assertGreaterEqual(payload.get("stable_file_hash_count"), 4)
            self.assertGreaterEqual(payload.get("rollback_file_hash_count"), 1)
            self.assertGreaterEqual(len(payload.get("entries", [])), 5)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_release_integrity_manifest_markdown_contains_sections(self) -> None:
        content = build_release_integrity_manifest_markdown(
            version_label="stage10-step4-part3",
            generated_at_utc="2026-02-25T18:40:00Z",
            stable_record_summary_path=Path("stable.json"),
            release_index_summary_path=Path("index.json"),
            manifest_result={
                "manifest_status": "pass",
                "record_status": "pass",
                "signoff_status": "pass",
                "index_status": "pass",
                "stable_release_path": "x",
                "rollback_candidate_count": 1,
                "stable_file_hash_count": 4,
                "rollback_file_hash_count": 2,
                "total_file_hash_count": 6,
                "blocker_count": 0,
                "blockers": [],
            },
            entries=[],
        )
        self.assertIn("## Manifest Result", content)
        self.assertIn("## File Hash Table", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

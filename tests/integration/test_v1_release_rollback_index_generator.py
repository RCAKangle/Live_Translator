import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_release_rollback_index import (
    build_release_rollback_index_markdown,
    discover_release_dirs,
    evaluate_release_index,
    generate_v1_release_rollback_index,
)


class V1ReleaseRollbackIndexGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_release_rollback_index_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_release_index_pass(self) -> None:
        root = Path("tests/.tmp/release_root_for_eval")
        releases = [root / "LiveTranslator_windows_x64_v1", root / "LiveTranslator_windows_x64_v0_9"]
        result = evaluate_release_index(
            signoff_summary={"signoff_status": "pass", "release_ready": True},
            release_dirs=releases,
            rollback_candidate_limit=5,
        )
        self.assertEqual(result["index_status"], "pass")
        self.assertEqual(result["release_count"], 2)
        self.assertEqual(result["rollback_candidate_count"], 1)

    def test_discover_release_dirs_filters_prefix(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            (temp_dir / "LiveTranslator_windows_x64_v1").mkdir()
            (temp_dir / "build").mkdir()
            discovered = discover_release_dirs(temp_dir)
            self.assertEqual(len(discovered), 1)
            self.assertTrue(discovered[0].name.startswith("LiveTranslator_windows_x64_v"))
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_generate_v1_release_rollback_index_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            releases_root = temp_dir / "releases"
            releases_root.mkdir(parents=True, exist_ok=True)
            (releases_root / "LiveTranslator_windows_x64_v1").mkdir()
            (releases_root / "LiveTranslator_windows_x64_v0_9").mkdir()

            signoff = temp_dir / "signoff.summary.json"
            signoff.write_text(
                json.dumps({"signoff_status": "pass", "release_ready": True}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "index.md"
            summary = temp_dir / "index.summary.json"
            output = generate_v1_release_rollback_index(
                version_label="stage10-step4-part1",
                signoff_summary_json=signoff,
                releases_root=releases_root,
                rollback_candidate_limit=3,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Release Rollback Index", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("index_status"), "pass")
            self.assertEqual(payload.get("release_count"), 2)
            self.assertGreaterEqual(payload.get("rollback_candidate_count"), 1)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_release_rollback_index_markdown_contains_sections(self) -> None:
        content = build_release_rollback_index_markdown(
            version_label="stage10-step4-part1",
            generated_at_utc="2026-02-25T18:00:00Z",
            signoff_summary_path=Path("dev_artifacts/acceptance/signoff.summary.json"),
            releases_root=Path("dev_artifacts/releases"),
            index_result={
                "index_status": "pass",
                "signoff_status": "pass",
                "release_ready": True,
                "release_count": 2,
                "stable_release_path": "x",
                "rollback_candidate_count": 1,
                "rollback_candidate_paths": ["y"],
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Release Decision", content)
        self.assertIn("## Rollback Candidates", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

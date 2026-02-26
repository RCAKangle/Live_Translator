import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_release_handover_packet import (
    build_release_handover_packet_markdown,
    evaluate_handover_packet,
    generate_v1_release_handover_packet,
)


class V1ReleaseHandoverPacketGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_release_handover_packet_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_handover_packet_pass(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            notes = temp_dir / "notes.md"
            package_notes = temp_dir / "RELEASE_NOTES.md"
            notes.write_text("ok", encoding="utf-8")
            package_notes.write_text("ok", encoding="utf-8")

            result = evaluate_handover_packet(
                stable_record_summary={
                    "record_status": "pass",
                    "release_ready": True,
                    "signoff_status": "pass",
                    "index_status": "pass",
                    "stable_release_path": str(temp_dir),
                },
                release_integrity_summary={"manifest_status": "pass"},
                release_index_summary={"index_status": "pass", "rollback_candidate_paths": [str(temp_dir)]},
                release_notes_summary={
                    "release_manifest_found": True,
                    "markdown_path": str(notes),
                    "package_notes_path": str(package_notes),
                },
            )
            self.assertEqual(result["handover_status"], "pass")
            self.assertTrue(result["ready_for_distribution"])
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_generate_v1_release_handover_packet_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            stable = temp_dir / "stable"
            rollback = temp_dir / "rollback"
            stable.mkdir(parents=True, exist_ok=True)
            rollback.mkdir(parents=True, exist_ok=True)
            (stable / "Start-LiveTranslator.ps1").write_text("ok", encoding="utf-8")
            (rollback / "Start-LiveTranslator.ps1").write_text("ok", encoding="utf-8")

            notes = temp_dir / "notes.md"
            package_notes = stable / "RELEASE_NOTES.md"
            notes.write_text("ok", encoding="utf-8")
            package_notes.write_text("ok", encoding="utf-8")

            stable_record = temp_dir / "stable_record.summary.json"
            integrity = temp_dir / "integrity.summary.json"
            release_index = temp_dir / "release_index.summary.json"
            release_notes = temp_dir / "release_notes.summary.json"
            stable_record.write_text(
                json.dumps(
                    {
                        "record_status": "pass",
                        "release_ready": True,
                        "signoff_status": "pass",
                        "index_status": "pass",
                        "stable_release_path": str(stable),
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            integrity.write_text(json.dumps({"manifest_status": "pass"}) + "\n", encoding="utf-8")
            release_index.write_text(
                json.dumps({"index_status": "pass", "rollback_candidate_paths": [str(rollback)]}) + "\n",
                encoding="utf-8",
            )
            release_notes.write_text(
                json.dumps(
                    {
                        "release_manifest_found": True,
                        "markdown_path": str(notes),
                        "package_notes_path": str(package_notes),
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            output_markdown = temp_dir / "handover.md"
            output_summary = temp_dir / "handover.summary.json"
            output = generate_v1_release_handover_packet(
                version_label="stage10-step4-part4",
                stable_record_summary_json=stable_record,
                release_integrity_summary_json=integrity,
                release_index_summary_json=release_index,
                release_notes_summary_json=release_notes,
                output_file=output_markdown,
                summary_json_file=output_summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(output_summary.exists())
            content = output_markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Release Handover Packet", content)
            payload = json.loads(output_summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("handover_status"), "pass")
            self.assertTrue(payload.get("ready_for_distribution"))
            self.assertEqual(payload.get("blocker_count"), 0)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_release_handover_packet_markdown_contains_sections(self) -> None:
        content = build_release_handover_packet_markdown(
            version_label="stage10-step4-part4",
            generated_at_utc="2026-02-25T19:00:00Z",
            stable_record_summary_path=Path("stable.json"),
            release_integrity_summary_path=Path("integrity.json"),
            release_index_summary_path=Path("index.json"),
            release_notes_summary_path=Path("notes.json"),
            handover_result={
                "handover_status": "pass",
                "ready_for_distribution": True,
                "record_status": "pass",
                "manifest_status": "pass",
                "index_status": "pass",
                "release_ready": True,
                "release_notes_ready": True,
                "stable_release_path": "x",
                "rollback_candidate_count": 1,
                "rollback_primary_path": "y",
                "launch_command": "a",
                "rollback_command": "b",
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Handover Result", content)
        self.assertIn("## Operations", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_cleanup_inventory import (
    build_cleanup_commands,
    build_v1_1_cleanup_inventory_markdown,
    collect_cleanup_inventory,
    evaluate_cleanup_inventory,
    generate_v1_1_cleanup_inventory,
)


class V11CleanupInventoryGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_cleanup_inventory_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_collect_cleanup_inventory(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            (temp_dir / "dev_artifacts" / "cache" / "pycache").mkdir(parents=True, exist_ok=True)
            (temp_dir / "tests" / ".tmp").mkdir(parents=True, exist_ok=True)
            manual_root = temp_dir / "dev_artifacts" / "manual_tests"
            result_root = manual_root / "results"
            roadmap_root = temp_dir / "dev_artifacts" / "roadmap"
            manual_root.mkdir(parents=True, exist_ok=True)
            result_root.mkdir(parents=True, exist_ok=True)
            roadmap_root.mkdir(parents=True, exist_ok=True)
            (manual_root / "stage10_step5_part1.ps1").write_text("# test\n", encoding="utf-8")
            (result_root / "stage10_step5_part1").mkdir(parents=True, exist_ok=True)
            (roadmap_root / "V1_1_x_stage10_step5_part1.md").write_text("# x\n", encoding="utf-8")

            inventory = collect_cleanup_inventory(project_root=temp_dir)
            self.assertGreaterEqual(len(inventory.get("cache_targets", [])), 1)
            self.assertEqual(len(inventory.get("manual_scripts", [])), 1)
            self.assertEqual(len(inventory.get("manual_result_dirs", [])), 1)
            self.assertEqual(len(inventory.get("roadmap_outputs", [])), 1)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_evaluate_cleanup_inventory_ready(self) -> None:
        inventory = {
            "cache_targets": ["dev_artifacts/cache/pycache"],
            "manual_scripts": [f"s{i}" for i in range(11)],
            "manual_result_dirs": [f"r{i}" for i in range(10)],
            "roadmap_outputs": ["x"],
        }
        commands = build_cleanup_commands(inventory)
        result = evaluate_cleanup_inventory(
            signoff_summary={"signoff_status": "pass", "approval_scope": "v1.1_iteration_execution"},
            inventory=inventory,
            cleanup_commands=commands,
        )
        self.assertEqual(result["cleanup_status"], "ready")
        self.assertEqual(result["blocker_count"], 0)

    def test_generate_v1_1_cleanup_inventory_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            signoff = temp_dir / "signoff.summary.json"
            signoff.write_text(
                json.dumps({"signoff_status": "pass", "approval_scope": "v1.1_iteration_execution"}) + "\n",
                encoding="utf-8",
            )
            markdown = temp_dir / "cleanup.md"
            summary = temp_dir / "cleanup.summary.json"
            output = generate_v1_1_cleanup_inventory(
                version_label="stage10-step5-part11",
                signoff_summary_json=signoff,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertIn("cleanup_status", payload)
            self.assertIn("cleanup_commands", payload)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_markdown_contains_sections(self) -> None:
        content = build_v1_1_cleanup_inventory_markdown(
            version_label="stage10-step5-part11",
            generated_at_utc="2026-02-25T22:00:00Z",
            signoff_summary_path=Path("signoff.json"),
            inventory_result={
                "cleanup_status": "ready",
                "signoff_status": "pass",
                "approval_scope": "v1.1_iteration_execution",
                "manual_script_count": 11,
                "result_dir_count": 10,
                "cache_target_count": 1,
                "roadmap_output_count": 10,
                "cleanup_command_count": 4,
                "blocker_count": 0,
                "blockers": [],
            },
            inventory={
                "cache_targets": ["a"],
                "manual_scripts": ["b"],
                "manual_result_dirs": ["c"],
                "roadmap_outputs": ["d"],
            },
            cleanup_commands=["x"],
        )
        self.assertIn("## Cleanup Readiness", content)
        self.assertIn("## Cache Targets", content)
        self.assertIn("## Suggested Cleanup Commands", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

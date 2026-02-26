import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_1_risk_register import (
    build_v1_1_risk_register_markdown,
    evaluate_risk_register,
    generate_v1_1_risk_register,
)


class V11RiskRegisterGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_1_risk_register_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_evaluate_risk_register_ready(self) -> None:
        result = evaluate_risk_register(
            backlog_summary={"backlog_status": "ready"},
            milestone_summary={"plan_status": "ready"},
            risk_items=[
                {"level": "high", "owner": "a", "mitigation": "m"},
                {"level": "medium", "owner": "b", "mitigation": "m"},
            ],
        )
        self.assertEqual(result["register_status"], "ready")
        self.assertEqual(result["total_risk_count"], 2)
        self.assertEqual(result["high_risk_count"], 1)

    def test_generate_v1_1_risk_register_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            backlog = temp_dir / "backlog.summary.json"
            milestone = temp_dir / "milestone.summary.json"
            backlog.write_text(json.dumps({"backlog_status": "ready"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            milestone.write_text(json.dumps({"plan_status": "ready"}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            markdown = temp_dir / "risk.md"
            summary = temp_dir / "risk.summary.json"
            output = generate_v1_1_risk_register(
                version_label="stage10-step5-part3",
                backlog_summary_json=backlog,
                milestone_summary_json=milestone,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1.1 Risk Register", content)
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("register_status"), "ready")
            self.assertGreaterEqual(payload.get("total_risk_count"), 3)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_v1_1_risk_register_markdown_contains_sections(self) -> None:
        content = build_v1_1_risk_register_markdown(
            version_label="stage10-step5-part3",
            generated_at_utc="2026-02-25T20:10:00Z",
            backlog_summary_path=Path("backlog.json"),
            milestone_summary_path=Path("milestone.json"),
            risk_items=[
                {
                    "risk_id": "R1",
                    "title": "t",
                    "level": "high",
                    "owner": "o",
                    "status": "open",
                    "trigger": "x",
                    "mitigation": "m",
                }
            ],
            register_result={
                "register_status": "ready",
                "backlog_status": "ready",
                "plan_status": "ready",
                "total_risk_count": 1,
                "high_risk_count": 1,
                "mitigation_missing_count": 0,
                "owner_missing_count": 0,
                "blocker_count": 0,
                "blockers": [],
            },
        )
        self.assertIn("## Register Readiness", content)
        self.assertIn("## Risk Table", content)
        self.assertIn("## Risk Details", content)
        self.assertIn("## Blockers", content)


if __name__ == "__main__":
    unittest.main()

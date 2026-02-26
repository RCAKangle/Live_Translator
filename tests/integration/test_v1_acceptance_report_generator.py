import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_report import (
    build_acceptance_report_markdown,
    evaluate_acceptance_result,
    generate_v1_acceptance_report,
    load_scenario_metrics,
)


class V1AcceptanceReportGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_report_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def _write_scenario_report(self, scenario_dir: Path, scenario: str, avg_char_f1: float) -> None:
        payload = {
            "scenario": scenario,
            "sample_count": 5,
            "metrics": {
                "exact_match_rate": 0.2,
                "avg_char_f1": avg_char_f1,
                "avg_length_ratio": 0.95,
                "below_threshold_rate": 0.0,
                "quality_threshold": 0.75,
            },
        }
        (scenario_dir / f"{scenario}_report.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def test_evaluate_acceptance_result_pass(self) -> None:
        result = evaluate_acceptance_result(
            readiness_summary={
                "step1_status": "pass",
                "gate_status": "pass",
                "ready_item_count": 9,
                "coverage_total_item_count": 9,
                "missing_evidence_count": 0,
            },
            clearance_summary={
                "certificate_status": "pass",
                "blocker_open_count": 0,
                "issue_open_count": 0,
            },
            scenario_metrics=[
                {"avg_char_f1": 0.95, "below_threshold_rate": 0.0},
                {"avg_char_f1": 0.94, "below_threshold_rate": 0.0},
                {"avg_char_f1": 0.96, "below_threshold_rate": 0.0},
            ],
        )
        self.assertEqual(result["acceptance_status"], "pass")
        self.assertEqual(result["missing_evidence_count"], 0)
        self.assertEqual(result["issue_open_count"], 0)

    def test_generate_v1_acceptance_report_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            readiness = temp_dir / "readiness.summary.json"
            clearance = temp_dir / "clearance.summary.json"
            scenario_dir = temp_dir / "scenario_reports"
            scenario_dir.mkdir(parents=True, exist_ok=True)
            self._write_scenario_report(scenario_dir, "live", 0.949)
            self._write_scenario_report(scenario_dir, "video", 0.9386)
            self._write_scenario_report(scenario_dir, "meeting", 0.963)

            readiness.write_text(
                json.dumps(
                    {
                        "step1_status": "pass",
                        "gate_status": "pass",
                        "ready_item_count": 9,
                        "coverage_total_item_count": 9,
                        "missing_evidence_count": 0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            clearance.write_text(
                json.dumps(
                    {
                        "certificate_status": "pass",
                        "blocker_open_count": 0,
                        "issue_open_count": 0,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            markdown = temp_dir / "acceptance_report.md"
            summary = temp_dir / "acceptance_report.summary.json"
            output = generate_v1_acceptance_report(
                version_label="stage10-step3-part1",
                readiness_summary_json=readiness,
                clearance_summary_json=clearance,
                scenario_reports_dir=scenario_dir,
                output_file=markdown,
                summary_json_file=summary,
            )
            self.assertTrue(output.exists())
            self.assertTrue(summary.exists())
            content = markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Acceptance Report", content)
            self.assertIn("## Functional Validation", content)
            self.assertIn("## Performance Validation", content)
            self.assertIn("stage10-step3-part1", content)

            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("acceptance_status"), "pass")
            self.assertEqual(payload.get("certificate_status"), "pass")
            self.assertEqual(len(payload.get("scenario_metrics", [])), 3)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_load_scenario_metrics_requires_all_scenarios(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            scenario_dir = temp_dir / "scenario_reports"
            scenario_dir.mkdir(parents=True, exist_ok=True)
            self._write_scenario_report(scenario_dir, "live", 0.95)
            self._write_scenario_report(scenario_dir, "video", 0.94)
            with self.assertRaises(FileNotFoundError):
                load_scenario_metrics(scenario_dir)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_acceptance_report_markdown_contains_sections(self) -> None:
        content = build_acceptance_report_markdown(
            version_label="stage10-step3-part1",
            generated_at_utc="2026-02-25T17:00:00Z",
            readiness_summary_path=Path("dev_artifacts/acceptance/readiness.summary.json"),
            clearance_summary_path=Path("dev_artifacts/acceptance/clearance.summary.json"),
            scenario_reports_dir=Path("dev_artifacts/manual_tests/results/stage8_step4"),
            scenario_metrics=[
                {
                    "scenario": "live",
                    "sample_count": 5,
                    "exact_match_rate": 0.2,
                    "avg_char_f1": 0.949,
                    "avg_length_ratio": 0.961,
                    "below_threshold_rate": 0.0,
                }
            ],
            acceptance_result={
                "acceptance_status": "pass",
                "step1_status": "pass",
                "gate_status": "pass",
                "coverage_ready_count": 9,
                "coverage_total_count": 9,
                "missing_evidence_count": 0,
                "certificate_status": "pass",
                "blocker_open_count": 0,
                "issue_open_count": 0,
                "average_char_f1": 0.949,
                "worst_char_f1": 0.949,
                "max_below_threshold_rate": 0.0,
                "acceptance_blockers": [],
            },
        )
        self.assertIn("## Limitations", content)
        self.assertIn("## Next Plan", content)
        self.assertIn("## Final Conclusion", content)


if __name__ == "__main__":
    unittest.main()

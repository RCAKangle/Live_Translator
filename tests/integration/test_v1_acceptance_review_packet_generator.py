import json
import shutil
import unittest
from pathlib import Path
from uuid import uuid4

from scripts.generate_v1_acceptance_review_packet import (
    build_review_packet_markdown,
    evaluate_review_packet,
    generate_v1_acceptance_review_packet,
    inspect_required_sections,
)


class V1AcceptanceReviewPacketGeneratorTests(unittest.TestCase):
    def _workspace_temp_dir(self) -> Path:
        base = Path("tests") / ".tmp"
        base.mkdir(parents=True, exist_ok=True)
        case_dir = base / f"v1_acceptance_review_packet_{uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        return case_dir

    def test_inspect_required_sections_detects_missing(self) -> None:
        report = "# V1\n## Functional Validation\n"
        missing = inspect_required_sections(report)
        self.assertGreaterEqual(len(missing), 1)

    def test_evaluate_review_packet_pass(self) -> None:
        report = "\n".join(
            [
                "## Functional Validation",
                "## Performance Validation",
                "## Limitations",
                "## Next Plan",
                "## Final Conclusion",
            ]
        )
        result = evaluate_review_packet(
            acceptance_summary={
                "acceptance_status": "pass",
                "acceptance_blockers": [],
                "scenario_metrics": [1, 2, 3],
            },
            report_markdown=report,
        )
        self.assertEqual(result["review_status"], "pass")
        self.assertTrue(result["signoff_recommended"])

    def test_generate_v1_acceptance_review_packet_writes_outputs(self) -> None:
        temp_dir = self._workspace_temp_dir()
        try:
            report_path = temp_dir / "acceptance.md"
            summary_path = temp_dir / "acceptance.summary.json"
            report_path.write_text(
                "\n".join(
                    [
                        "## Functional Validation",
                        "## Performance Validation",
                        "## Limitations",
                        "## Next Plan",
                        "## Final Conclusion",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            summary_path.write_text(
                json.dumps(
                    {
                        "acceptance_status": "pass",
                        "acceptance_blockers": [],
                        "scenario_metrics": [{"scenario": "live"}, {"scenario": "video"}, {"scenario": "meeting"}],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            output_markdown = temp_dir / "review_packet.md"
            output_summary = temp_dir / "review_packet.summary.json"
            output = generate_v1_acceptance_review_packet(
                version_label="stage10-step3-part2",
                acceptance_report_markdown=report_path,
                acceptance_report_summary_json=summary_path,
                output_file=output_markdown,
                summary_json_file=output_summary,
            )

            self.assertTrue(output.exists())
            self.assertTrue(output_summary.exists())
            markdown = output_markdown.read_text(encoding="utf-8")
            self.assertIn("V1 Acceptance Review Packet", markdown)
            payload = json.loads(output_summary.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("review_status"), "pass")
            self.assertEqual(payload.get("missing_section_count"), 0)
            self.assertTrue(payload.get("signoff_recommended"))
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_build_review_packet_markdown_contains_sections(self) -> None:
        content = build_review_packet_markdown(
            version_label="stage10-step3-part2",
            generated_at_utc="2026-02-25T17:20:00Z",
            acceptance_report_markdown_path=Path("dev_artifacts/acceptance/report.md"),
            acceptance_report_summary_path=Path("dev_artifacts/acceptance/report.summary.json"),
            review_result={
                "review_status": "pass",
                "signoff_recommended": True,
                "acceptance_status": "pass",
                "acceptance_blocker_count": 0,
                "scenario_metric_count": 3,
                "missing_section_count": 0,
                "missing_sections": [],
                "failed_checks": [],
            },
        )
        self.assertIn("## Review Result", content)
        self.assertIn("## Missing Sections", content)
        self.assertIn("## Failed Checks", content)


if __name__ == "__main__":
    unittest.main()

import json
import shutil
import unittest
import uuid
from contextlib import contextmanager
from pathlib import Path

from services.backend.quality import ScenarioSample, char_f1, evaluate_scenario, load_samples_jsonl


class ScenarioValidationQualityTests(unittest.TestCase):
    @contextmanager
    def workspace_temp_dir(self):
        base_dir = Path("tests") / ".tmp"
        base_dir.mkdir(parents=True, exist_ok=True)
        case_dir = base_dir / f"case_{uuid.uuid4().hex}"
        case_dir.mkdir(parents=True, exist_ok=False)
        try:
            yield case_dir
        finally:
            shutil.rmtree(case_dir, ignore_errors=True)

    def test_char_f1_scores_expected_ranges(self) -> None:
        self.assertEqual(char_f1("hello", "hello"), 1.0)
        self.assertEqual(char_f1("hello", ""), 0.0)
        self.assertLess(char_f1("hello world", "world"), 0.8)

    def test_load_samples_jsonl_and_evaluate_report(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            sample_path = temp_dir / "samples.jsonl"
            sample_path.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "source_text": "s1",
                                "expected_translation": "alpha beta",
                                "actual_translation": "alpha beta",
                            }
                        ),
                        json.dumps(
                            {
                                "source_text": "s2",
                                "expected_translation": "gamma delta",
                                "actual_translation": "gamma",
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            samples = load_samples_jsonl(sample_path)
            report = evaluate_scenario(scenario="video", samples=samples, quality_threshold=0.8)
            self.assertEqual(report["scenario"], "video")
            self.assertEqual(report["sample_count"], 2)
            self.assertAlmostEqual(report["metrics"]["exact_match_rate"], 0.5)
            self.assertGreater(report["metrics"]["avg_char_f1"], 0.7)
            self.assertEqual(len(report["samples"]), 2)
            self.assertTrue(report["samples"][1]["below_threshold"])

    def test_load_samples_rejects_invalid_json(self) -> None:
        with self.workspace_temp_dir() as temp_dir:
            sample_path = temp_dir / "broken.jsonl"
            sample_path.write_text("{bad json}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_samples_jsonl(sample_path)

    def test_evaluate_rejects_empty_samples(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_scenario(scenario="live", samples=[], quality_threshold=0.7)

    def test_evaluate_accepts_dataclass_samples(self) -> None:
        report = evaluate_scenario(
            scenario="meeting",
            samples=[
                ScenarioSample(source_text="s", expected_translation="abc", actual_translation="abc"),
                ScenarioSample(source_text="s2", expected_translation="def", actual_translation="de"),
            ],
            quality_threshold=0.6,
        )
        self.assertEqual(report["sample_count"], 2)
        self.assertIn("metrics", report)


if __name__ == "__main__":
    unittest.main()

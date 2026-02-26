from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class ScenarioSample:
    source_text: str
    expected_translation: str
    actual_translation: str


def load_samples_jsonl(path: Path) -> list[ScenarioSample]:
    lines = path.read_text(encoding="utf-8").splitlines()
    samples: list[ScenarioSample] = []
    for index, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid json at line {index}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"line {index} must be a json object")
        source_text = str(payload.get("source_text", "")).strip()
        expected = str(payload.get("expected_translation", "")).strip()
        actual = str(payload.get("actual_translation", "")).strip()
        if not source_text or not expected:
            raise ValueError(f"line {index} missing source_text or expected_translation")
        samples.append(
            ScenarioSample(
                source_text=source_text,
                expected_translation=expected,
                actual_translation=actual,
            )
        )
    if not samples:
        raise ValueError("no valid samples found")
    return samples


def char_f1(expected: str, actual: str) -> float:
    left = expected.strip()
    right = actual.strip()
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    expected_counter = Counter(left)
    actual_counter = Counter(right)
    overlap = sum(min(expected_counter[ch], actual_counter[ch]) for ch in expected_counter.keys())
    precision = overlap / len(right)
    recall = overlap / len(left)
    if precision == 0 or recall == 0:
        return 0.0
    return (2 * precision * recall) / (precision + recall)


def evaluate_scenario(
    *,
    scenario: str,
    samples: Iterable[ScenarioSample],
    quality_threshold: float = 0.7,
) -> dict[str, object]:
    if not (0 <= quality_threshold <= 1):
        raise ValueError("quality_threshold must be between 0 and 1")
    sample_list = list(samples)
    if not sample_list:
        raise ValueError("samples must not be empty")

    per_sample: list[dict[str, object]] = []
    exact_match_count = 0
    total_f1 = 0.0
    total_length_ratio = 0.0

    for index, sample in enumerate(sample_list, start=1):
        expected = sample.expected_translation.strip()
        actual = sample.actual_translation.strip()
        is_exact = expected == actual
        if is_exact:
            exact_match_count += 1
        score = round(char_f1(expected, actual), 4)
        total_f1 += score
        length_ratio = round((len(actual) / len(expected)) if expected else 0.0, 4)
        total_length_ratio += length_ratio
        per_sample.append(
            {
                "sample_index": index,
                "source_text": sample.source_text,
                "expected_translation": sample.expected_translation,
                "actual_translation": sample.actual_translation,
                "exact_match": is_exact,
                "char_f1": score,
                "length_ratio": length_ratio,
                "below_threshold": score < quality_threshold,
            }
        )

    total = len(sample_list)
    below_threshold_count = sum(1 for item in per_sample if item["below_threshold"])
    return {
        "scenario": scenario,
        "evaluated_at_ms": time.time_ns() // 1_000_000,
        "sample_count": total,
        "metrics": {
            "exact_match_rate": round(exact_match_count / total, 4),
            "avg_char_f1": round(total_f1 / total, 4),
            "avg_length_ratio": round(total_length_ratio / total, 4),
            "below_threshold_rate": round(below_threshold_count / total, 4),
            "quality_threshold": quality_threshold,
        },
        "samples": per_sample,
    }

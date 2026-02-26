from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.backend.quality import evaluate_scenario, load_samples_jsonl


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate scenario translation quality report.")
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--input-file", type=Path, required=True)
    parser.add_argument("--report-file", type=Path, required=True)
    parser.add_argument("--quality-threshold", type=float, default=0.7)
    return parser.parse_args()


def run() -> int:
    args = _parse_args()
    samples = load_samples_jsonl(args.input_file)
    report = evaluate_scenario(
        scenario=args.scenario,
        samples=samples,
        quality_threshold=args.quality_threshold,
    )
    args.report_file.parent.mkdir(parents=True, exist_ok=True)
    args.report_file.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"scenario": args.scenario, "sample_count": report["sample_count"], "metrics": report["metrics"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())

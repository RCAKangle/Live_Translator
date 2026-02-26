# V1 Acceptance Report

- Version Label: `stage10-step3-part1`
- Generated At (UTC): `2026-02-25T16:00:16Z`
- Readiness Summary: `D:\Kangle\Live_translator\tests\.tmp\v1_acceptance_report_0f317a57a10e4ebb8a4ba83002eae168\readiness.summary.json`
- Clearance Summary: `D:\Kangle\Live_translator\tests\.tmp\v1_acceptance_report_0f317a57a10e4ebb8a4ba83002eae168\clearance.summary.json`
- Scenario Reports Dir: `D:\Kangle\Live_translator\tests\.tmp\v1_acceptance_report_0f317a57a10e4ebb8a4ba83002eae168\scenario_reports`

## Functional Validation
- step1_status: `pass`
- gate_status: `pass`
- coverage_ready_count: `9`
- coverage_total_count: `9`
- missing_evidence_count: `0`
- certificate_status: `pass`
- blocker_open_count: `0`
- issue_open_count: `0`

## Performance Validation
| Scenario | Samples | Exact Match Rate | Avg Char F1 | Avg Length Ratio | Below Threshold Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| live | 5 | 0.2000 | 0.9490 | 0.9500 | 0.0000 |
| video | 5 | 0.2000 | 0.9386 | 0.9500 | 0.0000 |
| meeting | 5 | 0.2000 | 0.9630 | 0.9500 | 0.0000 |
- average_char_f1: `0.9502`
- worst_char_f1: `0.9386`
- max_below_threshold_rate: `0.0`

## Limitations
- Current release targets Windows desktop runtime.
- API mode requires valid provider key configuration before real-time session run.
- Local mode requires Ollama runtime and model readiness.

## Next Plan
- Add application-level audio source routing options.
- Expand export formats with SRT/JSON.
- Improve local ASR quality and startup guidance.

## Final Conclusion
- acceptance_status: `pass`
- blockers:
- None

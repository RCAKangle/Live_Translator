# Live Translator Release Notes

## Version Info
- Version: `v-stage9-step4-part2-manifest`
- Release Date (UTC): `2026-02-26T20:36:50Z`
- Platform: `windows-x64`
- Package Directory: `tests\.tmp\release_notes_generator_b398b90140dd49bcab8864881ef549ee\LiveTranslator_windows_x64_vstage9-step4-part2`
- Entrypoint: `LiveTranslator.exe`
- Launchers: Start-LiveTranslator.ps1, Start-LiveTranslator.cmd

## Changelog
- Added portable desktop release workflow with runtime layout support.
- Added onboarding quickstart flow for API mode and local mode guidance.
- Improved manual validation coverage for stage9 packaging and onboarding workflows.

## Known Issues
- Local quickstart depends on local Ollama installation and model availability.
- API mode requires valid provider API key and reachable network endpoint.
- Packaged size may include extra runtime dependencies from current Python environment.

## Troubleshooting
1. If app startup fails, run `Start-LiveTranslator.ps1 -NoBrowser` and inspect `runtime/logs/backend.log`.
2. If onboarding shows local dependency missing, run `ollama --version` then `ollama pull <model>`.
3. If transcription/translation is empty in API mode, re-check API key via Basic Settings and retry.

## Quick Start
1. Launch `LiveTranslator.exe` (or `Start-LiveTranslator.ps1`) and open `http://127.0.0.1:18080/ui`.
2. In `Quick Start Guide`, click `Switch To API Mode` and then `Quick Setup API` to save provider API key.
3. If needed, open `Basic Settings` panel to update API base URL, model, or switch to local mode.

## Blank-Machine Validation Checklist
1. Extract the release package to a writable folder and start `Start-LiveTranslator.ps1 -NoBrowser`.
2. Verify backend health endpoint `http://127.0.0.1:18080/health` returns status `ok`.
3. Open `http://127.0.0.1:18080/ui`, complete onboarding via `Quick Setup API` or local quickstart.
4. Confirm `runtime/config/app_config.json` and `runtime/logs/backend.log` are created after first launch.
5. Restart app and ensure onboarding status and runtime mode remain consistent.

## Validation Script Index
- `dev_artifacts\manual_tests\stage9_step1.ps1`
- `dev_artifacts\manual_tests\stage9_step2.ps1`
- `dev_artifacts\manual_tests\stage9_step3_part1.ps1`
- `dev_artifacts\manual_tests\stage9_step3_part2.ps1`
- `dev_artifacts\manual_tests\stage9_step3_part3.ps1`
- `dev_artifacts\manual_tests\stage9_step3_part4.ps1`
- `dev_artifacts\manual_tests\stage9_step3_part5.ps1`
- `dev_artifacts\manual_tests\stage9_step4_part1.ps1`
- `dev_artifacts\manual_tests\stage9_step4_part2.ps1`
- `dev_artifacts\manual_tests\stage9_step4_part3.ps1`
- `dev_artifacts\manual_tests\stage9_step4_part4.ps1`
- `dev_artifacts\manual_tests\stage9_step4_part5.ps1`
- `dev_artifacts\manual_tests\stage9_step5_part1.ps1`
- `dev_artifacts\manual_tests\stage9_step5_part2.ps1`
- `dev_artifacts\manual_tests\stage9_step5_part3.ps1`
- `dev_artifacts\manual_tests\stage9_step5_part4.ps1`
- `dev_artifacts\manual_tests\stage9_step5_part5.ps1`

## Verification Evidence
- `dev_artifacts\manual_tests\results\stage9_step5_part5\stage9_step5_part5_report_20260225_132321.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part5\stage9_step5_part5_report_20260225_131819.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part4\stage9_step5_part4_report_20260225_131436.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part4\stage9_step5_part4_report_20260225_130641.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part4\stage9_step5_part4_report_20260225_130306.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part4\stage9_step5_part4_report_20260225_125934.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part3\stage9_step5_part3_report_20260225_124301.json`
- `dev_artifacts\manual_tests\results\stage9_step5_part2\stage9_step5_part2_report_20260225_123427.json`

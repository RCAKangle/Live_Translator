# Live Translator Release Notes

## Version Info
- Version: `v-stage9-step4-part2-manifest`
- Release Date (UTC): `2026-02-25T11:58:41Z`
- Platform: `windows-x64`
- Package Directory: `tests\.tmp\release_notes_generator_1bf83cc77394459d8c0f93987b5a94b2\LiveTranslator_windows_x64_vstage9-step4-part2`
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

## Verification Evidence
- `dev_artifacts\manual_tests\results\stage9_step4_part2\stage9_step4_part2_report_20260225_115715.json`
- `dev_artifacts\manual_tests\results\stage9_step4_part2\stage9_step4_part2_report_20260225_115401.json`
- `dev_artifacts\manual_tests\results\stage9_step4_part1\stage9_step4_part1_report_20260225_114949.json`
- `dev_artifacts\manual_tests\results\stage9_step4_part1\stage9_step4_part1_report_20260225_114735.json`
- `dev_artifacts\manual_tests\results\stage9_step3_part5\stage9_step3_part5_report_20260225_114415.json`
- `dev_artifacts\manual_tests\results\stage9_step3_part5\stage9_step3_part5_report_20260225_113143.json`
- `dev_artifacts\manual_tests\results\stage9_step3_part4\stage9_step3_part4_report_20260225_112955.json`
- `dev_artifacts\manual_tests\results\stage9_step3_part4\stage9_step3_part4_report_20260225_112908.json`

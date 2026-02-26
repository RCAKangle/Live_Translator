# V1 Acceptance Coverage Matrix

- Version Label: `stage10-step1-part2`
- Generated At (UTC): `2026-02-25T13:29:50Z`

## Core Capabilities
| Item ID | Requirement Item | Automated Evidence | Manual Evidence | Status |
| --- | --- | --- | --- | --- |
| core_1 | System audio can be captured continuously. | `tests/backend/test_wasapi_loopback.py`<br>`tests/backend/test_audio_device_resilience.py` | `dev_artifacts/manual_tests/stage8_real_chain_verify.ps1` | `ready` |
| core_2 | Original and translated texts are updated in real time. | `tests/integration/test_interface_session_export_workflow.py` | `dev_artifacts/manual_tests/stage8_step5.ps1` | `ready` |
| core_3 | Pause/stop/restart flow is available and stable. | `tests/integration/test_interface_session_export_workflow.py` | `dev_artifacts/manual_tests/stage9_step5_part4.ps1` | `ready` |
| core_4 | Session can be exported to UTF-8 `.txt` with complete content. | `tests/integration/test_interface_session_export_workflow.py` | `dev_artifacts/manual_tests/stage9_step5_part4.ps1` | `ready` |
| core_5 | Live/video/meeting scenarios are readable and stable. | `tests/backend/test_scenario_validation_quality.py`<br>`tests/backend/test_runtime_stability_monitoring.py` | `dev_artifacts/manual_tests/stage8_step4.ps1` | `ready` |

## App Shape
| Item ID | Requirement Item | Automated Evidence | Manual Evidence | Status |
| --- | --- | --- | --- | --- |
| app_shape_1 | Users can launch the app directly after extracting the package. | `tests/integration/test_portable_app.py`<br>`tests/integration/test_desktop_shell.py` | `dev_artifacts/manual_tests/stage9_step5_part5.ps1` | `ready` |
| app_shape_2 | In API mode, entering API key enables real-time transcription/translation. | `tests/backend/test_onboarding_quickstart_api.py`<br>`tests/integration/test_onboarding_quickstart_workflow.py` | `dev_artifacts/manual_tests/stage9_step5_part2.ps1` | `ready` |
| app_shape_3 | In local mode, Ollama availability and model status are detectable. | `tests/backend/test_onboarding_quickstart_local.py`<br>`tests/backend/test_onboarding_status.py` | `dev_artifacts/manual_tests/stage9_step3_part4.ps1` | `ready` |
| app_shape_4 | When Ollama/model is missing, clear guidance and error messages are shown. | `tests/backend/test_onboarding_quickstart_local.py`<br>`tests/backend/test_onboarding_ui_panel.py` | `dev_artifacts/manual_tests/stage9_step3_part4.ps1` | `ready` |

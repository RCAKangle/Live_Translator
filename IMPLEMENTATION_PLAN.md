# IMPLEMENTATION_PLAN

## Stage 1: V1 Stack And Structure Freeze
**Goal**: Freeze V1 technical stack and repository directory structure for desktop shell, backend service, config and logs.
**Success Criteria**:
- A decision document exists and lists frozen stack choices for V1.
- The document defines source directories and portable runtime directories.
- Tradeoffs and non-goals are explicitly documented.
**Tests**:
- Verify `Context/development_plan.md` includes merged Step 1 details.
- Verify merged content includes: `技术栈冻结`, `目录结构约定`, `运行时目录约定`, `边界与非目标`.
**Status**: Complete

## Stage 2: Unified Configuration Center
**Goal**: Build a single configuration module for language, audio source, ASR/MT provider and export path.
**Success Criteria**:
- Configuration schema and default values are centralized.
- Runtime can load, validate and persist configuration.
- API and local mode share one config contract.
**Tests**:
- Unit tests for config load/save and schema validation.
- Invalid config produces user-readable errors.
**Status**: Complete

## Stage 3: Module Interface Contracts
**Goal**: Define stable interfaces for Audio Capture, ASR, Translation, Session and Exporter.
**Success Criteria**:
- Each module has explicit input/output types.
- Adapter pattern is defined for API and Ollama providers.
- Interface docs include error contracts.
**Tests**:
- Contract tests with mock adapters.
- Type checks pass for contracts package.
**Status**: Complete

## Stage 4: Minimum Runnable Skeleton
**Goal**: Deliver a runnable vertical slice that starts app, loads config and shows base UI.
**Success Criteria**:
- Desktop shell launches backend service.
- Base UI can start/stop a mock session.
- Health check between shell and backend is working.
**Tests**:
- Local smoke test for app startup and health endpoint.
- CI check for frontend and backend build.
**Status**: Complete

## Stage 5: Error Codes And Logging Standard
**Goal**: Establish user-facing error codes/messages and developer logs.
**Success Criteria**:
- Error taxonomy for audio, network, auth and model states exists.
- Logs are structured and rotated.
- UI maps backend errors to clear user prompts.
**Tests**:
- Unit tests for error mapping logic.
- Integration test for log creation and rotation.
**Status**: Complete

## Stage 6: Windows Loopback Audio Capture
**Goal**: Implement Windows system-output loopback capture as AudioCapture provider.
**Success Criteria**:
- A WASAPI loopback capture class exists and implements AudioCapture contract.
- Capture start/read/stop lifecycle works with backend abstraction.
- Hardware/library unavailability returns typed audio errors.
**Tests**:
- Unit test for start/read/stop happy path with fake backend.
- Unit test for backend unavailable path and read failure path.
**Status**: Complete

## Stage 7: Audio Buffering And Chunking
**Goal**: Implement fixed-frame chunking, timestamps, and queue buffering for captured PCM stream.
**Success Criteria**:
- Chunker splits PCM bytes into fixed-size AudioFrame units.
- Timestamp progression is deterministic by frame duration.
- Queue preserves order and applies bounded overflow policy.
**Tests**:
- Unit tests for frame splitting and remainder carry-over.
- Unit tests for queue order and drop-oldest overflow behavior.
**Status**: Complete

## Stage 8: Sample Rate And Channel Adaptation
**Goal**: Add PCM adaptation for target sample rates (16k/44.1k/48k) and mono/stereo conversion.
**Success Criteria**:
- PCM can be adapted between supported target sample rates.
- Channel conversion supports mono<->stereo.
- Unsupported rates/channels fail with typed validation errors.
**Tests**:
- Unit tests for resampling and channel conversion output shape.
- Unit tests for invalid target rate/channel handling.
**Status**: Complete

## Stage 9: Device Exception Handling
**Goal**: Handle device disconnect, reconnect, and permission-denied prompt during loopback capture.
**Success Criteria**:
- Read failures trigger bounded auto-reconnect attempts.
- Permission-denied errors include explicit user-facing hint.
- Reconnect exhaustion surfaces typed error with retry context.
**Tests**:
- Unit tests for reconnect success after transient read failure.
- Unit tests for permission-denied start error and reconnect exhaustion.
**Status**: Complete

## Stage 10: Visual Input Status
**Goal**: Expose visualizable input status including source, activity level and capture flag.
**Success Criteria**:
- Backend exposes audio input status endpoint with source and capture state.
- Status tracker computes volume activity from PCM frames.
- UI can display and refresh status fields.
**Tests**:
- Unit test for status tracker volume calculation and capture transitions.
- API test for status endpoint and session start/stop reflection.
**Status**: Complete

## Stage 11: Streaming ASR API Integration
**Goal**: Integrate streaming ASR adapter for API mode with authentication, timeout, and retry controls.
**Success Criteria**:
- OpenAI-compatible ASR adapter supports streaming event parsing into transcript segments.
- Missing API key fails fast with typed auth error.
- Timeout/network failures honor retry policy and surface typed network errors after exhaustion.
**Tests**:
- Unit tests for API key required, timeout retry-success, timeout retry-exhausted, and invalid event validation.
- Config tests for `retry_attempts` validation.
**Status**: Complete

## Stage 12: Partial/Final Aggregation
**Goal**: Implement partial/final transcript handling with deterministic segment aggregation.
**Success Criteria**:
- Partial updates are merged by segment id instead of duplicating entries.
- Final segments consume prior partial state and emit one aggregated final segment.
- Session end can flush remaining partial segments into final outputs.
**Tests**:
- Unit tests for partial merge, final consumption, flush behavior, empty-text ignore, and session-id validation.
**Status**: Complete

## Stage 13: Source Language Detection And Manual Switching
**Goal**: Support source-language auto-detection and manual override switching for ASR flow.
**Success Criteria**:
- ASR adapter supports `auto_detect_source` and `source_language` modes with strict validation.
- Auto-detect mode uses detected language from stream events.
- Manual mode sends language hint and normalizes output language to configured value.
- Backend provides runtime language mode read/update endpoints.
**Tests**:
- Adapter tests for auto-detect behavior, manual override behavior, runtime switching, and invalid mode combos.
- API tests for language mode read/update and validation error response.
**Status**: Complete

## Stage 14: Transcript Standard Record Schema
**Goal**: Define and implement a standard transcript record structure for text, timestamp, status and source.
**Success Criteria**:
- A standard transcript record model exists with required fields and serialization output.
- Transcript segments can be normalized into standard records with validation and time-range normalization.
- Records can be appended and listed by session for downstream processing.
**Tests**:
- Unit tests for schema fields, time normalization, session validation, store ordering, and serialization keys.
**Status**: Complete

## Stage 15: ASR Failure Degradation And Prompting
**Goal**: Implement ASR failure degradation and user-facing prompts for rate-limit, network and auth failures.
**Success Criteria**:
- ASR adapter classifies rate-limit/network failures with actionable hint metadata.
- Runtime ASR runner degrades supported failures to empty transcript output with mapped user prompts.
- Auth failures remain explicit and non-retriable; network/rate-limit remain retriable.
**Tests**:
- Adapter tests for timeout/network metadata and rate-limit hint classification.
- Runtime degradation tests for auth/network downgrade behavior and validation error passthrough.
- App error-mapping test for rate-limit prompt passthrough.
**Status**: Complete

## Stage 16: Session Pipeline Integration
**Goal**: Wire audio capture → ASR → translation → subtitle buffer into session start/stop/pause lifecycle in `main.py`.
**Success Criteria**:
- `start_session` launches a background thread that captures system audio, runs ASR, translates, and pushes results into `subtitle_buffer`.
- `pause_session` suspends processing; resume re-starts it.
- `stop_session` stops capture thread, flushes aggregator, and cleans up.
- `get_audio_status` reflects real capture activity level.
- `get_session_entries` returns real transcribed+translated subtitle entries.
- Pipeline errors are logged and degraded gracefully (no crash).
**Tests**:
- Smoke: start session → play system audio → poll entries → verify non-empty results.
- Stop session → thread is joined and resources released.
**Status**: Complete

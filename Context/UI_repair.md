# UI Repair Plan

## Execution Rules

1. Each sub-task is implemented in a small, reviewable change set.
2. After each sub-task, provide verification code and manual check list.
3. Move to next sub-task only after user confirms manual verification passed.
4. After user confirmation, write execution details into this file and mark the sub-task `Status: Completed`.

## Sub-task 1: Window Dragging and Titlebar Buttons

**Goal**: Fix non-draggable window and non-working minimize/maximize/close behavior for custom titlebar.

**Expected Code Changes**:
- Tauri capability permissions for window control commands.
- Frontend titlebar command error handling visibility (remove silent failure).

**Verification (Code/Runtime)**:
- Build/run desktop UI without permission-denied errors for window commands.
- Confirm drag region works and top-right three buttons work.

**Manual Checklist**:
- Can drag window from titlebar text region.
- Minimize works.
- Maximize/restore works.
- Close works.

**Status**: Completed

**Execution Notes**:
- Added Tauri window permissions in `apps/desktop_ui/src-tauri/capabilities/default.json`.
- Updated titlebar window action handlers to stop swallowing exceptions in `apps/desktop_ui/src/components/TitleBar.tsx`.
- Added inline titlebar error message for failed window actions.
- Fixed titlebar container positioning to `left-0 right-0` so right-most button is not clipped.
- Build verification passed: `npm.cmd run build` (desktop_ui).
- Rebuilt packaged executable: `npm.cmd run tauri build`.
- Manual verification passed by user (drag/minimize/maximize/close and close-button visibility).

## Sub-task 2: Playback Button Response and User Feedback

**Goal**: Fix "play button no response" by making command execution observable and resilient.

**Expected Code Changes**:
- Add loading/disabled state for control buttons.
- Show user-visible error when session command fails.
- Keep existing session state polling behavior consistent.

**Verification (Code/Runtime)**:
- Start/pause/stop shows immediate UI feedback.
- Failure path surfaces clear error text.

**Manual Checklist**:
- Click play: state changes to running.
- Click pause: state changes to paused.
- Click stop: state changes to stopped.
- Simulate backend unavailable: UI shows explicit error.

**Status**: Completed

**Execution Notes**:
- Enhanced `apps/desktop_ui/src/api/commands.ts`:
  - added 10s timeout for session commands,
  - wrapped network failures with explicit backend-unreachable message,
  - added structured backend error extraction,
  - improved non-200 error message details.
- Updated `apps/desktop_ui/src/components/ControlCenter.tsx`:
  - added command pending state (prevents repeated clicks),
  - added visible "Applying command..." feedback,
  - added inline user-visible command error message,
  - preserved existing polling-driven session state updates.
- Build verification passed: `npm.cmd run build` (desktop_ui).
- Rebuilt packaged executable: `npm.cmd run tauri build`.

## Sub-task 3: Onboarding Entry and Fallback Rendering

**Goal**: Ensure API/local model entry and API/base URL inputs are always reachable when needed.

**Expected Code Changes**:
- Keep onboarding entry visible and obvious.
- Render onboarding fallback UI when onboarding status fetch fails.
- Preserve first-launch guided flow.

**Verification (Code/Runtime)**:
- First launch shows onboarding entry.
- Status fetch failure still shows API/base URL/local mode inputs.

**Manual Checklist**:
- API Mode card visible with API Key and Base URL input.
- Local Mode card visible.
- Settings entry can open onboarding panel at any time.

**Status**: Completed

**Execution Notes**:
- Modified `apps/desktop_ui/src/components/OnboardingOverlay.tsx`:
  - Extracted `error` state from `useOnboarding`.
  - Added `isFallback` calculation (`!status && !!error`) to reliably detect fetch failures.
  - Adjusted modal render conditions (`shouldShow`) to not early-return `null` when status is missing, ensuring the onboarding modal can always render if `isOpen` is true or if `isFallback` is true.
  - Added contextual fallback messaging for the header text and API mode instructions.
  - Safeguarded `status.local_mode.ready` lookup by replacing it with a safe `localModeReady` boolean default.
- Build verification passed: `npm.cmd run build` (desktop_ui).
- Rebuilt packaged executable executing: `npm.cmd run tauri build`.

## Sub-task 4: Startup Chain and API Endpoint Robustness

**Goal**: Avoid "button no response" caused by backend not ready or fixed URL mismatch.

**Expected Code Changes**:
- Startup script health-check before launching desktop window.
- Configurable API base URL with clear fallback rules.

**Verification (Code/Runtime)**:
- Startup fails fast with clear message if backend not ready.
- Frontend resolves API base URL correctly in packaged mode.

**Manual Checklist**:
- Normal launch succeeds and controls work.
- Backend startup failure shows explicit message and exits.

**Status**: Completed

**Execution Notes**:
- Fixed Tauri Window Layout causing transparency to blend with other applications by removing `max-width` restrictions on `#root` and giving `body` solid `bg-gray-950`.
- Modified `Start-LiveTranslator.bat` to verify backend health endpoint before launching the Tauri UI.
- Added a PowerShell `MessageBox` prompt in `Start-LiveTranslator.bat` so if the backend fails (e.g., from missing environment variables or Python errors), a clear UI window pops up alerting the user.
- Verified `api/config.ts` logic (`window.location.port`) correctly routes Tauri unpackaged requests to Vite's proxy and packaged requests to `127.0.0.1:18080/api`.
- Added configurable frontend backend-endpoint resolution in `apps/desktop_ui/src/api/config.ts` with priority: URL query `apiBaseUrl` -> `localStorage` key `live_translator.api_base_url` -> default fallback.
- Added API base URL normalization/validation to ignore invalid overrides and keep deterministic fallback behavior.
- Build verification passed: `npm.cmd run build` (desktop_ui).
- Manual verification passed by user in dev mode: valid override endpoint works; invalid endpoint shows explicit command error.
- Added desktop-visible backend endpoint controls in `apps/desktop_ui/src/components/OnboardingOverlay.tsx`:
  - `Desktop Backend API URL` input
  - `Apply` action persists override and reloads UI
  - `Reset` action clears override and reloads UI
  - inline validation error for invalid URL formats
- Exported override helpers in `apps/desktop_ui/src/api/config.ts`: `getApiBaseUrlOverride`, `setApiBaseUrlOverride`, `clearApiBaseUrlOverride`.
- Build verification passed: `npm.cmd run build` (desktop_ui).
- Manual verification passed by user in desktop mode (Tauri): endpoint input visible, apply/reset works, invalid input shows explicit error.

## Sub-task 5: Regression Tests and Final Validation

**Goal**: Add/adjust tests and run targeted verification for modified behavior.

**Expected Code Changes**:
- Add or update tests for modified logic paths.
- Document final verification summary.

**Verification (Code/Runtime)**:
- Targeted tests pass.
- Manual regression checklist passed.

**Manual Checklist**:
- Re-run key path: titlebar, session controls, onboarding, startup flow.

**Status**: Completed

**Execution Notes**:
- Step 1 — Test Infrastructure + Config Unit Tests:
  - Installed `vitest` and `jsdom` as dev dependencies.
  - Added `"test": "vitest run"` script to `apps/desktop_ui/package.json`.
  - Updated `vite.config.ts` to import from `vitest/config` and set `test.environment: 'jsdom'`.
  - Created `apps/desktop_ui/src/api/config.test.ts` with 14 unit tests covering `setApiBaseUrlOverride` (9), `getApiBaseUrlOverride` (3), `clearApiBaseUrlOverride` (2).
  - All 14 tests pass. Build verification passed.
  - Manual verification passed by user.
- Step 2 — Manual Regression Checklist:
  - Titlebar: drag, minimize, maximize/restore, close — all passed.
  - Session controls: play, pause, stop, error feedback — all passed.
  - Onboarding: settings button, API/Local mode cards, close overlay — all passed.
  - Startup & API endpoint: normal launch, backend API URL config, apply/reset — all passed.
  - Tests: `npm.cmd run test` (14 pass), `npm.cmd run build` (success) — all passed.
  - Manual verification passed by user.

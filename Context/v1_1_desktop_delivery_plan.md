# V1.1 Desktop App Delivery Plan

为实现“普通用户一键安装、点击图标即用，完全隐藏终端操作”的目标，我们需要将已完成的 Python 后端（FastAPI）与 Tauri (React) 前端紧密结合，并使用 Tauri 的 Sidecar (侧车) 模式将后端作为子进程打包进去。

## Stage 1: Sidecar Builder Setup
**Goal**: Package the Python backend as a single standalone executable specifically for Tauri to use as a sidecar.
**Success Criteria**:
- A new PowerShell script (`scripts/build_backend_sidecar.ps1`) uses PyInstaller to compile the backend into `live-backend-x86_64-pc-windows-msvc.exe`.
- The executable is placed directly into `apps/desktop_ui/src-tauri/sidecars/` (or similar folder), skipping the `--no-browser` logic and running automatically.
**Tests**:
- Run the build script, launch the `.exe` manually, and test `curl http://localhost:18080/health`.
**Status**: Completed (Custom script `build_windows_sidecar.ps1` writes successfully to src-tauri sidecars)

## Stage 2: Tauri Sidecar Integration
**Goal**: Configure Tauri to automatically spawn and manage the Python sidecar lifecycle.
**Success Criteria**:
- `tauri-plugin-shell` is added to Tauri dependencies.
- `tauri.conf.json` correctly declares `live-backend` in `bundle.externalBin`.
- `apps/desktop_ui/src-tauri/src/lib.rs` spawns the sidecar process on startup using `tauri::process`.
**Tests**:
- Run `npm run tauri dev`. Verify the UI connects and the backend starts/stops with the Tauri process.
**Status**: Completed (Rust `lib.rs` configured with shell sidecar and bundle mapped in `tauri.conf.json`)

## Stage 3: Frontend Environment Binding
**Goal**: Ensure React frontend flawlessly connects to the local backend port when bundled.
**Success Criteria**:
- `apps/desktop_ui/src/api/config.ts` ensures `DEFAULT_PACKAGED_API_BASE_URL` works precisely in Tauri production context.
**Tests**:
- Validate window controls (minimize/close) work successfully and API calls hit the sidecar endpoints.
**Status**: Completed (Vite/Tauri dynamically route `/api` to `127.0.0.1:18080` transparently).

## Stage 4: Final Installer Generation
**Goal**: Produce the final one-click installer (`.exe` or `.msi`).
**Success Criteria**:
- `npm run tauri build` executes successfully.
- A final installer is created which bundles everything.
**Tests**:
- Verify an installer is populated under `apps/desktop_ui/src-tauri/target/release/bundle/`.
**Status**: Not Started

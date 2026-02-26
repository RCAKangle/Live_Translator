@echo off
setlocal
cd /d "%~dp0"

echo [Live Translator Dev] Checking Environment...

if not exist ".venv\Scripts\python.exe" (
    echo [Live Translator Dev] First time setup detected. Installing Python dependencies...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    
    echo [Live Translator Dev] Installing Node.js UI dependencies...
    cd apps\desktop_ui
    call npm install
    cd ..\..
) else (
    echo [Live Translator Dev] Environment found. skipping install...
)

echo [Live Translator Dev] Starting Backend Server...

:: Start backend as module so project root is on sys.path
start "LiveTranslatorBackend" /MIN cmd /c "".venv\Scripts\python.exe" -m apps.desktop.portable_app --no-browser 1>runtime\logs\backend_stdout.log 2>runtime\logs\backend_stderr.log"

echo [Live Translator Dev] Waiting for backend health endpoint...
set /a RETRIES=20
:WAIT_BACKEND
".venv\Scripts\python.exe" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:18080/health', timeout=1)" > nul 2>&1
if not errorlevel 1 goto BACKEND_READY
set /a RETRIES-=1
if %RETRIES% LEQ 0 goto BACKEND_FAILED
timeout /t 1 /nobreak > nul
goto WAIT_BACKEND

:BACKEND_FAILED
echo [Live Translator Dev] Backend failed to start. See runtime\logs\backend_stderr.log
powershell -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('Backend failed to start in DEV mode.', 'Live Translator Error', 'OK', 'Error')" > nul 2>&1
taskkill /FI "WINDOWTITLE eq LiveTranslatorBackend*" /T /F > nul 2>&1
exit /b 1

:BACKEND_READY
echo [Live Translator Dev] Backend is ready.

echo [Live Translator Dev] Launching UI in DEV mode...
cd apps\desktop_ui
call npm run tauri dev

echo [Live Translator Dev] Desktop Window Closed. Cleaning up backend...
taskkill /FI "WINDOWTITLE eq LiveTranslatorBackend*" /T /F > nul 2>&1

echo [Live Translator Dev] Done!
exit /b 0

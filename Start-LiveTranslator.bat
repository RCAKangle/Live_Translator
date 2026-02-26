@echo off
setlocal
cd /d "%~dp0"

echo [Live Translator] Starting Backend Server...
set "PYTHON_EXE="
set "UI_EXE="

if exist "apps\desktop_ui\src-tauri\target\release\app.exe" (
  set "UI_EXE=apps\desktop_ui\src-tauri\target\release\app.exe"
)
if not defined UI_EXE if exist "LiveTranslator.exe" (
  set "UI_EXE=LiveTranslator.exe"
)
if not defined UI_EXE (
  echo [Live Translator] Desktop executable not found.
  call :SHOW_ERROR "You are running from source. Please use Start-DevMode.bat instead of Start-LiveTranslator.bat to automatically install dependencies and launch."
  exit /b 1
)
echo [Live Translator] Using desktop executable: %UI_EXE%

:: Prefer project venv Python when available and usable
if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe -c "import uvicorn" > nul 2>&1
  if not errorlevel 1 set "PYTHON_EXE=%cd%\.venv\Scripts\python.exe"
)

:: Fallback: pick first non-WindowsApps python from PATH
if not defined PYTHON_EXE (
  for /f "delims=" %%I in ('where python 2^>nul') do (
    echo %%I | find /I "\\WindowsApps\\python.exe" > nul
    if errorlevel 1 (
      set "PYTHON_EXE=%%I"
      goto PYTHON_SELECTED
    )
  )
)

:PYTHON_SELECTED
if not defined PYTHON_EXE (
  echo [Live Translator] Python interpreter not found.
  exit /b 1
)

"%PYTHON_EXE%" -c "import uvicorn" > nul 2>&1
if errorlevel 1 (
  echo [Live Translator] Selected Python is missing uvicorn: %PYTHON_EXE%
  call :SHOW_ERROR "Selected Python is missing uvicorn: %PYTHON_EXE%"
  exit /b 1
)

echo [Live Translator] Using Python: %PYTHON_EXE%

:: Start backend as module so project root is on sys.path
start "LiveTranslatorBackend" /MIN cmd /c ""%PYTHON_EXE%" -m apps.desktop.portable_app --no-browser 1>runtime\logs\backend_stdout.log 2>runtime\logs\backend_stderr.log"

echo [Live Translator] Waiting for backend health endpoint...
set /a RETRIES=20
:WAIT_BACKEND
"%PYTHON_EXE%" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:18080/health', timeout=1)" > nul 2>&1
if not errorlevel 1 goto BACKEND_READY
set /a RETRIES-=1
if %RETRIES% LEQ 0 goto BACKEND_FAILED
timeout /t 1 /nobreak > nul
goto WAIT_BACKEND

:BACKEND_FAILED
echo [Live Translator] Backend failed to start. See runtime\logs\backend_stderr.log
call :SHOW_ERROR "Backend failed to start. See runtime\logs\backend_stderr.log for details."
taskkill /FI "WINDOWTITLE eq LiveTranslatorBackend*" /T /F > nul 2>&1
exit /b 1

:BACKEND_READY
echo [Live Translator] Backend is ready.

echo [Live Translator] Launching Desktop Window...
:: Start the Tauri executable and WAIT for it to close
start /WAIT "" "%UI_EXE%"
if errorlevel 1 (
  echo [Live Translator] Desktop window process exited with error.
  call :SHOW_ERROR "Desktop window failed to start. Check that the desktop executable can run normally."
  taskkill /FI "WINDOWTITLE eq LiveTranslatorBackend*" /T /F > nul 2>&1
  exit /b 1
)

echo [Live Translator] Desktop Window Closed. Cleaning up backend...
taskkill /FI "WINDOWTITLE eq LiveTranslatorBackend*" /T /F > nul 2>&1

echo [Live Translator] Done!
exit /b 0

:SHOW_ERROR
powershell -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('%~1', 'Live Translator Error', 'OK', 'Error')" > nul 2>&1
exit /b 0

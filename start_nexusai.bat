@echo off
setlocal EnableExtensions
chcp 65001 >nul

set "FORCE_LEGACY_GUI=0"
set "FORCE_WEB_GUI=1"
if /I "%~1"=="--legacy-gui" (
  set "FORCE_LEGACY_GUI=1"
  set "FORCE_WEB_GUI=0"
)
if /I "%~1"=="--web-gui" (
  set "FORCE_LEGACY_GUI=0"
  set "FORCE_WEB_GUI=1"
)

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%.") do set "PROJECT_DIR=%%~fI"
set "FRONTEND_DIR=%PROJECT_DIR%\frontend"
set "FRONTEND_URL=http://127.0.0.1:8080"

set "VENV_DIR=%PROJECT_DIR%\..\.venv"
if not exist "%VENV_DIR%\Scripts\activate.bat" set "VENV_DIR=%PROJECT_DIR%\.venv"
set "PYTHON_EXE=%VENV_DIR%\Scripts\python.exe"

if not exist "%VENV_DIR%\Scripts\activate.bat" (
  echo [ERROR] Could not find venv activate script.
  echo Looked in:
  echo   %PROJECT_DIR%\.venv
  echo   %PROJECT_DIR%\..\.venv
  pause
  exit /b 1
)

if not exist "%PYTHON_EXE%" (
  echo [ERROR] Could not find venv python executable: %PYTHON_EXE%
  pause
  exit /b 1
)

echo [INFO] Using venv: %VENV_DIR%
echo [INFO] Using python: %PYTHON_EXE%

echo [INFO] Killing previous NexusAI frontend/backend instances...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'python.exe' -and $_.CommandLine -match '(jarvis_gui\.py|api_server\.py)') -or ($_.Name -match 'node(\.exe)?' -and $_.CommandLine -match 'vite') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" 1>nul 2>nul

echo [INFO] Ensuring backend/frontend dependencies are installed...
"%PYTHON_EXE%" -m pip install --upgrade pip
"%PYTHON_EXE%" -m pip install -r "%PROJECT_DIR%\requirements.txt"
if errorlevel 1 (
  echo [WARN] requirements.txt install had errors. Installing critical runtime packages...
  "%PYTHON_EXE%" -m pip install groq python-dotenv fastapi "uvicorn[standard]" pystray pillow SpeechRecognition pyautogui requests gTTS numpy sounddevice
)

if not exist "%PROJECT_DIR%\logs" mkdir "%PROJECT_DIR%\logs"
type nul > "%PROJECT_DIR%\logs\backend.log"
type nul > "%PROJECT_DIR%\logs\frontend.log"
type nul > "%PROJECT_DIR%\logs\webui.log"

set "NPM_EXE="
if "%FORCE_WEB_GUI%"=="1" (
  where npm >nul 2>nul
  if not errorlevel 1 (
    for /f "delims=" %%N in ('where npm') do (
      set "NPM_EXE=%%N"
      goto npm_found
    )
  )
)

:npm_found
if defined NPM_EXE (
  if exist "%FRONTEND_DIR%\package.json" (
    echo [INFO] Installing web frontend dependencies...
    call "%NPM_EXE%" --prefix "%FRONTEND_DIR%" install
  ) else (
    echo [WARN] Frontend package.json not found. Will fallback to Python GUI.
    set "NPM_EXE="
  )
) else (
  if "%FORCE_LEGACY_GUI%"=="1" (
    echo [INFO] Legacy GUI mode active by default.
  ) else (
    echo [WARN] npm not found for web mode. Falling back to Python GUI.
  )
)

echo [INFO] Starting backend API server...
start "NexusAI Backend" cmd /k "chcp 65001>nul && cd /d "%PROJECT_DIR%" && "%PYTHON_EXE%" -X utf8 "%PROJECT_DIR%\api_server.py" --host 127.0.0.1 --port 8000 1>>"%PROJECT_DIR%\logs\backend.log" 2>>&1"

timeout /t 2 >nul

if defined NPM_EXE (
  echo [INFO] Starting web frontend at http://127.0.0.1:8080...
  start "NexusAI Web UI" cmd /k "chcp 65001>nul && cd /d "%FRONTEND_DIR%" && call "%NPM_EXE%" run dev -- --host 127.0.0.1 --port 8080 1>>"%PROJECT_DIR%\logs\webui.log" 2>>&1"

  timeout /t 2 >nul
  call :open_desktop_webui
) else (
  echo [INFO] Starting Python desktop GUI...
  start "NexusAI Frontend GUI" cmd /k "chcp 65001>nul && cd /d "%PROJECT_DIR%" && "%PYTHON_EXE%" -X utf8 "%PROJECT_DIR%\jarvis_gui.py" 1>>"%PROJECT_DIR%\logs\frontend.log" 2>>&1"
)

echo [OK] NexusAI launch commands sent.
echo [OK] Logs: %PROJECT_DIR%\logs\backend.log, %PROJECT_DIR%\logs\webui.log, %PROJECT_DIR%\logs\frontend.log
echo [OK] Use --web-gui to launch the new web desktop window mode.
endlocal
goto :eof

:open_desktop_webui
set "EDGE_EXE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not exist "%EDGE_EXE%" set "EDGE_EXE=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"

if exist "%EDGE_EXE%" (
  echo [INFO] Opening NEXUS AI desktop window via Edge app mode...
  start "NexusAI Desktop" "%EDGE_EXE%" --new-window --app=%FRONTEND_URL%
  goto :eof
)

set "CHROME_EXE=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME_EXE%" set "CHROME_EXE=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"

if exist "%CHROME_EXE%" (
  echo [INFO] Opening NEXUS AI desktop window via Chrome app mode...
  start "NexusAI Desktop" "%CHROME_EXE%" --new-window --app=%FRONTEND_URL%
  goto :eof
)

echo [WARN] Edge/Chrome app mode unavailable. Opening default browser tab.
start "NexusAI Frontend" %FRONTEND_URL%
goto :eof

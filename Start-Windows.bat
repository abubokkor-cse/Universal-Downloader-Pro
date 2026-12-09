@echo off
setlocal EnableDelayedExpansion
title Universal Downloader Pro - Auto Setup & Launcher
cd /d "%~dp0"

echo ===================================================
echo   Universal Downloader Pro - Windows Auto Setup
echo ===================================================
echo.

:: 1. Ensure winget is available if dependencies are missing
set "NEED_REFRESH=0"

:: 2. Check / Install Python
where python >nul 2>&1
if errorlevel 1 (
    echo [1/4] Python not found. Installing Python 3.12 via winget...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    set "NEED_REFRESH=1"
) else (
    echo [1/4] Python found.
)

:: 3. Check / Install FFmpeg
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo [2/4] FFmpeg not found. Installing FFmpeg via winget...
    winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
    set "NEED_REFRESH=1"
) else (
    echo [2/4] FFmpeg found.
)

:: 4. Check / Install Deno (required by yt-dlp for YouTube JS challenges)
where deno >nul 2>&1
if errorlevel 1 (
    echo [3/4] Deno not found. Installing Deno via winget...
    winget install -e --id DenoLand.Deno --accept-package-agreements --accept-source-agreements
    set "NEED_REFRESH=1"
) else (
    echo [3/4] Deno found.
)

:: Refresh PATH if anything was just installed
if "%NEED_REFRESH%"=="1" (
    for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P"
)

where python >nul 2>&1
if errorlevel 1 (
    echo.
    echo [ERROR] Python could not be found on PATH yet.
    echo Please close this window, open a new one, and run Start-Windows.bat again.
    pause
    exit /b 1
)

:: 5. Setup Virtual Environment & Python Packages
if not exist ".venv\Scripts\python.exe" (
    echo [4/4] Creating Python virtual environment...
    python -m venv .venv
)

".venv\Scripts\python.exe" -c "import flask, yt_dlp, curl_cffi" >nul 2>&1
if errorlevel 1 (
    echo [4/4] Installing backend dependencies (Flask, yt-dlp, curl_cffi)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
) else (
    echo [4/4] Backend dependencies ready.
)

:: 6. Start Server & Open Browser App Window
echo.
echo Starting Universal Downloader Pro at http://localhost:5000 ...
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5000/api/config' -TimeoutSec 1 | Out-Null; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    start "Universal Downloader Pro Server" /MIN ".venv\Scripts\python.exe" backend\app.py
    timeout /t 2 /nobreak >nul
)

set "CHROME_EXE="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "CHROME_EXE=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "CHROME_EXE=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "CHROME_EXE=%LocalAppData%\Google\Chrome\Application\chrome.exe"

if defined CHROME_EXE (
    start "" "%CHROME_EXE%" --app=http://localhost:5000
) else (
    start "" "http://localhost:5000"
)

echo Ready! You can minimize the server window while downloading.
exit /b 0

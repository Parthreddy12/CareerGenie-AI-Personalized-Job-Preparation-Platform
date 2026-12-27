@echo off
setlocal EnableExtensions
title CareerGenie AI - Unified Server

cd /d "%~dp0"

echo ============================================================
echo   CareerGenie AI - Unified Application Server
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at .venv\Scripts\python.exe
    echo Create it with:
    echo   python -m venv .venv
    echo   .venv\Scripts\pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"

echo [1/4] Checking Python dependencies...
"%PYTHON_EXE%" -c "import flask, werkzeug, flask_cors, dotenv, requests, jwt, pymupdf, pdfplumber, docx, pymysql, cryptography" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] One or more required Python packages are missing.
    echo Run: .venv\Scripts\pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

echo [2/4] Checking environment configuration...
if not exist ".env" (
    echo [WARNING] .env file was not found in the project root.
    echo Copy .env.example to .env and configure:
    echo   GEMINI_API_KEY, FLASK_SECRET_KEY, DB_HOST, DB_USER, DB_PASSWORD, DB_NAME=CareerGenie
    echo Or set INTERVIEW_STORAGE=sqlite in .env for local testing without MySQL.
    echo Starting without .env defaults to local SQLite storage with AI disabled.
    echo.
)

set "APP_HOST=127.0.0.1"
set "APP_PORT=5000"
for /f "usebackq tokens=1,2 delims=|" %%A in (`.venv\Scripts\python.exe -c "import os; from dotenv import load_dotenv; load_dotenv('.env'); h=(os.getenv('HOST') or '').strip() or '127.0.0.1'; p=(os.getenv('PORT') or '').strip() or '5000'; print(h + '|' + p)"`) do (
    set "APP_HOST=%%A"
    set "APP_PORT=%%B"
)
set "BROWSER_HOST=%APP_HOST%"
if "%BROWSER_HOST%"=="0.0.0.0" set "BROWSER_HOST=127.0.0.1"
if "%BROWSER_HOST%"=="::" set "BROWSER_HOST=127.0.0.1"
set "BASE_URL=http://%BROWSER_HOST%:%APP_PORT%"

echo [3/4] Checking port %APP_PORT% for existing server...
"%PYTHON_EXE%" -c "import socket, sys; s=socket.socket(); s.settimeout(0.5); r=s.connect_ex(('%BROWSER_HOST%', %APP_PORT%)); s.close(); sys.exit(0 if r==0 else 1)" >nul 2>&1
if errorlevel 1 goto start_server

echo [INFO] Port %APP_PORT% is already in use. Checking server health...
"%PYTHON_EXE%" -c "import urllib.request, json, sys; d=json.loads(urllib.request.urlopen('%BASE_URL%/api/health', timeout=2).read().decode()); h=urllib.request.urlopen('%BASE_URL%/frontend/home.html', timeout=2).status; m=d.get('modules') or {}; sys.exit(0 if d.get('unified') and m.get('aptitude') and m.get('job_preparation') and h==200 else 1)" >nul 2>&1
if not errorlevel 1 (
    echo [INFO] CareerGenie AI is already running with all modules at %BASE_URL%/frontend/home.html
    echo Opening it in your browser...
    start "" "%BASE_URL%/frontend/home.html"
    exit /b 0
)

echo [WARNING] An older or different server is using port %APP_PORT%.
echo           (This can cause "404 Not Found" on /frontend/home.html.)
set "PORT_PID="
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%APP_PORT% .*LISTENING"') do set "PORT_PID=%%P"
if not defined PORT_PID (
    echo [ERROR] Could not identify the process on port %APP_PORT%.
    echo Stop that process manually or set a different PORT in .env and try again.
    echo.
    pause
    exit /b 1
)

echo           Process ID (PID) listening on port %APP_PORT%: %PORT_PID%
choice /c YN /n /m "Stop PID %PORT_PID% and start the latest CareerGenie AI server? [Y/N]: "
if errorlevel 2 (
    echo [INFO] Startup cancelled. Existing process was not stopped.
    pause
    exit /b 1
)

echo [INFO] Stopping PID %PORT_PID%...
taskkill /PID %PORT_PID% /F >nul 2>&1
timeout /t 1 /nobreak >nul

:start_server
echo [4/4] Starting the unified CareerGenie AI Flask server...
echo.
echo   Home Page          : %BASE_URL%/frontend/home.html
echo   Aptitude Test      : %BASE_URL%/frontend/Aptitude.html
echo   Coding Practice    : %BASE_URL%/frontend/Coding.html
echo   AI Interview       : %BASE_URL%/frontend/Ai-interview.html
echo   Job Preparation    : %BASE_URL%/frontend/Job-Preparation.html
echo   Progress Dashboard : %BASE_URL%/frontend/Progress-Dashboard.html
echo   Health Check       : %BASE_URL%/api/health
echo.
echo   Your browser will open automatically once the server is ready.
echo   To stop the server: Press Ctrl+C in this window,
echo   or click "Exit Application" in the website footer.
echo ============================================================
echo.

set "OPEN_BROWSER=1"
"%PYTHON_EXE%" "%~dp0backend\app.py"
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo [INFO] CareerGenie AI stopped with exit code %EXIT_CODE%. Review messages above.
) else (
    echo [INFO] CareerGenie AI server stopped cleanly.
)
pause
exit /b %EXIT_CODE%

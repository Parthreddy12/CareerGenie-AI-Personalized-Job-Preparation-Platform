
@echo off
title CareerGenie AI Server

cd /d "%~dp0"

echo Starting CareerGenie AI...

call .venv\Scripts\activate.bat

python backend\app.py

pause

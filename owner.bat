@echo off
cd /d "%~dp0"
python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/health',timeout=4)" >nul 2>&1
if errorlevel 1 (
  echo Start start.bat first. Wait for the dashboard to open, then run owner.bat again.
  pause
  exit /b 1
)
python connect_owner.py
if errorlevel 1 pause

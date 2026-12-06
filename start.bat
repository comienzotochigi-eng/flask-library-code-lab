@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run: creating .venv and installing packages. Please wait...
  python -m venv .venv
  if errorlevel 1 goto :err
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :err
)
".venv\Scripts\python.exe" lab.py
pause
goto :eof
:err
echo.
echo Setup failed. Install Python 3 from python.org (check Add python.exe to PATH), then run this file again.
pause

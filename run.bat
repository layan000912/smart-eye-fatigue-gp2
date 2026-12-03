@echo off
REM Double-click to run Smart Eye Fatigue on Windows (needs Python 3.12 64-bit).
REM No parentheses inside echo lines: an unescaped closing parenthesis breaks batch blocks.
cd /d "%~dp0"

if exist venv\Scripts\python.exe goto have_venv
echo Creating virtual environment with Python 3.12 ...
py -3.12 -m venv venv
if errorlevel 1 goto no_python

:have_venv
echo Checking project dependencies - the first run takes several minutes ...
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto pip_failed

venv\Scripts\python.exe ui\main.py
if errorlevel 1 pause
exit /b 0

:no_python
echo.
echo Python 3.12 was not found. Install it from https://www.python.org/downloads/release/python-3120/
echo MediaPipe 0.10.14 needs Python 3.12 64-bit, not 3.13.
pause
exit /b 1

:pip_failed
echo.
echo Package installation failed. Check your internet connection and run this file again.
pause
exit /b 1

@echo off
cd /d "%~dp0.."
if not exist venv\Scripts\python.exe (
    echo Project virtual environment not found. Run run.bat once first.
    pause
    exit /b 1
)
set PY=venv\Scripts\python.exe
echo === Smart Eye Fatigue diagnostics ===
%PY% -m pytest -q
if errorlevel 1 echo WARNING: Some automated tests failed or dependencies are missing.
echo.
echo === UI screenshot check ===
%PY% diagnostics\ui_visual_smoke.py
echo.
echo === Live camera and MediaPipe check ===
%PY% diagnostics\camera_diagnostic.py
echo.
echo Diagnostic run finished. Review the messages above and output\ui_visual_check\ screenshots.
pause

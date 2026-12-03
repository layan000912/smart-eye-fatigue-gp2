@echo off
REM Builds SmartEye.exe on Windows (needs Python 3.12). Run by double-clicking this file.
REM Result: dist\SmartEye\SmartEye.exe  (+ a shortcut on your Desktop)
cd /d "%~dp0"
echo === 1/5 Creating build environment ===
if not exist venv\Scripts\python.exe (
    py -3.12 -m venv venv
    if errorlevel 1 (
        echo Python 3.12 was not found. Install it from https://www.python.org/downloads/release/python-3120/
        pause
        exit /b 1
    )
)
echo === 2/5 Installing packages ===
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller pillow
if errorlevel 1 ( echo Package installation failed. & pause & exit /b 1 )
echo === 3/5 Building the app (takes a few minutes) ===
venv\Scripts\python.exe -m PyInstaller smart_eye.spec --noconfirm
if errorlevel 1 ( echo Build failed. & pause & exit /b 1 )
echo === 4/5 Self-test ===
dist\SmartEye\SmartEye.exe --selftest
if errorlevel 1 ( echo Packaged app self-test failed. No shortcut was created. & pause & exit /b 1 )
echo === 5/5 Creating Desktop shortcut ===
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Smart Eye.lnk'); $s.TargetPath='%~dp0dist\SmartEye\SmartEye.exe'; $s.WorkingDirectory='%~dp0dist\SmartEye'; $s.IconLocation='%~dp0assets\logo.ico'; $s.Save()"
if errorlevel 1 ( echo Desktop shortcut creation failed. & pause & exit /b 1 )
echo.
echo Done. Double-click "Smart Eye" on your Desktop.
pause

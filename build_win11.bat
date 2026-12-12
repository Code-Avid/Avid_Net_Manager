@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install --upgrade pip
py -3 -m pip install -r requirements-build.txt
if not exist tools\SrumECmd.exe (
  echo ERROR: tools\SrumECmd.exe is missing.
  echo Add the official .NET Framework 4.7.2 build and its companion DLL files to tools.
  pause
  exit /b 1
)
if not exist ui\fonts\Vazir-Bold.ttf (
  echo WARNING: ui\fonts\Vazir-Bold.ttf is missing - Persian text will use a fallback font.
)
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name AvidManager_Win11 ^
  --add-data "tools;tools" ^
  --add-data "ui;ui" ^
  --collect-submodules webview ^
  --paths src src\main.py
if errorlevel 1 exit /b 1
echo Build complete: dist\AvidManager_Win11.exe
pause

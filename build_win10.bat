@echo off
setlocal
cd /d "%~dp0"

echo === Installing build tools ===
py -3 -m pip install --upgrade pip
py -3 -m pip install "pyinstaller>=6.10,<7" "pywebview>=5.3,<6"
if errorlevel 1 (
  echo ERROR: pip install failed.
  pause
  exit /b 1
)

py -3 -c "import webview"
if errorlevel 1 (
  echo ERROR: pywebview is not installed correctly.
  pause
  exit /b 1
)

if not exist tools\SrumECmd.exe (
  echo ERROR: tools\SrumECmd.exe is missing.
  echo Add the official .NET Framework 4.7.2 build and its companion DLL files to tools.
  pause
  exit /b 1
)
if not exist ui\fonts\Vazir-Bold.ttf (
  echo WARNING: ui\fonts\Vazir-Bold.ttf is missing - Persian text will use a fallback font.
)

set ICON=
if exist assets\app.ico set ICON=--icon assets\app.ico

echo === Building ===
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name AvidManager_Win10 ^
  --add-data "tools;tools" ^
  --add-data "ui;ui" ^
  --add-data "assets;assets" ^
  %ICON% ^
  --collect-all webview ^
  --collect-all pythonnet ^
  --collect-all clr_loader ^
  --paths src src\main.py
if errorlevel 1 (
  echo ERROR: build failed.
  pause
  exit /b 1
)
echo.
echo Build complete: dist\AvidManager_Win10.exe
pause

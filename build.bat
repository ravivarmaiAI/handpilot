@echo off
rem Builds HandPilot.exe in this folder. Close HandPilot first.
cd /d "%~dp0"
set PY=python
echo Building HandPilot.exe ...
"%PY%" -m PyInstaller --noconfirm HandPilot.spec --distpath build\dist --workpath build\work
if errorlevel 1 (
  echo.
  echo Build FAILED. If it says "No module named webview", run:
  echo   "%PY%" -m pip install pywebview
  pause
  exit /b 1
)
if exist HandPilot.exe move /y HandPilot.exe build\HandPilot_old.exe >nul
copy /y build\dist\HandPilot.exe HandPilot.exe >nul
echo.
echo Done: %~dp0HandPilot.exe
pause

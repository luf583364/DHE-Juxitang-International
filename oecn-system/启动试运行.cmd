@echo off
chcp 65001 >nul
title OECN - Website and Business Workspace
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 请先按 docs\runbook.md 完成首次初始化。
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "tools\start.py" start --no-browser
if errorlevel 1 (
  if /i not "%~1"=="--no-browser" pause
  exit /b 1
)
echo.
echo Website:   http://127.0.0.1:8877/
echo Workspace: http://127.0.0.1:8877/app/
echo Login:     http://127.0.0.1:8877/app/login/
echo The service runs in the background. Closing this window will not stop it.
if /i not "%~1"=="--no-browser" start "" "http://127.0.0.1:8877/"
exit /b 0

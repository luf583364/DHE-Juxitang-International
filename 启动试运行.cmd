@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 请先按 docs\runbook.md 完成首次初始化。
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "tools\start.py" start
if errorlevel 1 pause

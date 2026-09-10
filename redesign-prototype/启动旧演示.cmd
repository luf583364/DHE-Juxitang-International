@echo off
chcp 65001 >nul
title OECN - Archived Demo Preview
cd /d "%~dp0"
where python >nul 2>nul
if not errorlevel 1 (
  python "%~dp0preview.py" %*
  goto done
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0preview.py" %*
  goto done
)
echo Python 3 was not found. Please install Python 3 and try again.
exit /b 1
:done
if errorlevel 1 pause

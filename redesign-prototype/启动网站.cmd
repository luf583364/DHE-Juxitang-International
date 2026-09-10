@echo off
chcp 65001 >nul
title OECN - Website and Business Workspace
if not exist "%~dp0..\oecn-system\启动试运行.cmd" (
  echo The business system was not found beside this demo folder.
  echo Restore the oecn-system folder before starting the connected website.
  if /i not "%~1"=="--no-browser" pause
  exit /b 1
)
call "%~dp0..\oecn-system\启动试运行.cmd" %*
exit /b %errorlevel%

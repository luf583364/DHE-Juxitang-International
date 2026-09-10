@echo off
chcp 65001 >nul
call "%~dp0oecn-system\启动试运行.cmd" %*
exit /b %errorlevel%

@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo OECN 独立本地试运行 - 首次初始化
echo 只创建本项目数据库和五个产品型号，不连接原站、不发送邮件。
echo 管理员密码由你自行设置，没有默认密码，请勿使用原网站密码。
if not exist ".venv\Scripts\python.exe" (
  echo 请先按 docs\runbook.md 安装本项目运行环境。
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "tools\setup_local.py"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" "manage.py" migrate --noinput
if errorlevel 1 goto failed
".venv\Scripts\python.exe" "manage.py" seed_products
if errorlevel 1 goto failed
echo 现在创建初始管理员，已有管理员时按 Ctrl+C 退出即可，不影响已有账号。
".venv\Scripts\python.exe" "manage.py" createsuperuser
if errorlevel 1 goto failed
echo 初始化完成。以后双击 启动试运行.cmd 即可。
pause
exit /b 0
:failed
echo 请检查上面的提示；不会清空已有数据。可参阅 docs\runbook.md。
pause
exit /b 1

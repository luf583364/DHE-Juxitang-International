# 本机试运行操作手册

系统仅供内部测试数据验收，网站首页为 `http://127.0.0.1:8877/`，业务工作台为 `http://127.0.0.1:8877/app/`。首页产品与询价入口已连接该工作台。不是公网生产部署，不发送真实邮件。关机和休眠会中断服务。

## 首次初始化

本机现有环境已安装时，可以双击项目根目录的 `首次初始化.cmd`，交互式设置首个管理员；没有默认密码。此入口仅供首次使用，已有账号后无需重跑；升级请使用下述停服、备份、显式迁移流程。

在 `oecn-system` 项目目录打开 PowerShell。现有 `.venv` 已安装时不用重建；换机器时先用兼容的 Python 3.12 创建环境并安装锁定依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe tools/setup_local.py
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_products
.\.venv\Scripts\python.exe manage.py createsuperuser
```

`createsuperuser` 会交互式询问管理员邮箱和密码。自行设置独有密码，没有默认密码；不要把密码放进命令参数、日志、截图或代码。初始管理员负责后续邀请客户和销售、关联企业、分配销售。

`setup_local.py` 只创建一次本机密钥，已有配置不会被覆盖。迁移仅在首次初始化和升级时显式执行；日常启动不自动迁移、重建数据库、导入业务示例或创建账号。若有备份，请先备份再升级。

## 日常启动与停止

- 双击项目内 `启动试运行.cmd`：后台启动并打开 8877 网站首页；重复启动复用已验证的同一实例。首页可进入工作台或发起询价。
- 上级目录 `启动网站.cmd` 和旧 `redesign-prototype/启动网站.cmd` 已统一转到该入口，避免误开 8765。旧演示另用 `redesign-prototype/启动旧演示.cmd` 打开，外网展示配置不变。
- 使用 `启动试运行.cmd --no-browser` 或兼容入口的同名参数，可只启动服务、不打开浏览器。
- 双击 `停止试运行.cmd`：通过本机控制协议验证项目路径、数据目录及随机凭据，等待请求完成后停止；Windows 还持有已验证实例的只读等待句柄，确认进程真正退出和日志句柄关闭，不按裸 PID 结束进程。
- 命令行也可使用 `.\.venv\Scripts\python.exe tools/start.py start --no-browser`、`status` 或 `stop`。

启动只绑定 `127.0.0.1:8877`，不自动选择其他端口，不绑定 `0.0.0.0`。未知服务占用端口时明确拒绝，不会接管或关闭它。`var/run.json` 保存私有控制凭据，不要分享；它不是业务账号密码。访问 URL、邀请令牌及表单正文不写进访问日志。

若提示有待执行迁移，先停止、备份，再显式运行 `manage.py migrate`。若提示维护锁存在，先核实是否仍有启动或备份进程；确认之前不要手动删除 `var/maintenance.lock`。若未知服务占端口，请由操作者识别其用途并决定处理方式，脚本不会强制终止它。

## 一致性备份

```powershell
.\.venv\Scripts\python.exe tools/backup.py
```

工具持有生命周期锁，停止该数据目录对应的已验证试运行实例，并在 SQLite 写锁内使用原生 backup API 创建数据库快照、校验并复制所有已登记附件。备份期间不能重新通过启动器启动；不与资料写入并行。发现文件缺失、损坏、数据库引用错误或磁盘写入失败时明确失败，不保留冒充成功的压缩包。

成功输出位于 `backups/trial-时间-随机标识.zip`，包括：数据库、历史与当前私有附件、文件大小及 SHA-256 清单。不包括本机 `secret.key`、进程凭据、代码、日志或虚拟环境。不覆盖同名备份、不自动删除旧备份；备份完成后系统保持停止，需要时自行再次启动。

**备份数据库仍含业务数据、密码摘要及私有测试发件箱，因此备份本身也是敏感资料。** 不要放进旧演示目录、静态目录、公开云盘或外网共享。默认只做同机手动备份，不等同异地灾备；本方案没有加密归档或自动上传。

## 恢复到新隔离目录

```powershell
.\.venv\Scripts\python.exe tools/restore.py "backups\实际备份文件.zip"
```

默认创建新的 `backups/restored-时间-随机标识` 数据目录，或用 `--destination "完整的新目录路径"` 指定。目标已存在即拒绝，不能覆盖当前 `var`、工作区根目录或旧站目录。不会递归清空任何工作区；失败时只移除这次恢复新建的文件。

恢复会校验 ZIP 路径、重复条目、数据库完整性/外键、附件清单、大小和 SHA-256，原始附件字节不变。恢复目录生成新的本机密钥，不从共享归档导入密钥；账号及密码摘要保留，旧会话失效，需要重新登录。

先停掉当前试运行，再指定恢复后的目录启动验收：

```powershell
.\.venv\Scripts\python.exe tools/start.py stop
.\.venv\Scripts\python.exe tools/start.py start --data-dir "完整的恢复目录路径"
.\.venv\Scripts\python.exe tools/start.py stop --data-dir "完整的恢复目录路径"
```

使用恢复目录时，停止/状态命令也要带同一个 `--data-dir`；不能用另一个数据目录的凭据停止实例。原 `var` 始终不变。当前代码须与备份架构兼容，若启动提示待迁移，先保留归档，再对恢复目录显式迁移，不能修改原数据：

```powershell
$env:OECN_VAR_DIR = "完整的恢复目录路径"
.\.venv\Scripts\python.exe manage.py migrate
Remove-Item Env:OECN_VAR_DIR
```

验收至少检查：订单数量、订单当前合同与历史版本、下载原文件、跨企业不能访问、重新登录生效。测试覆盖真实新 Django 进程读取还原库与受控下载，不仅验证 ZIP 能解压。

## 验证与部署边界

```powershell
$env:OECN_TESTING = '1'
$env:OECN_TEST_DB = "$PWD\var\test-operations.sqlite3"
.\.venv\Scripts\python.exe manage.py test tests.test_launcher tests.test_backup --noinput
Remove-Item Env:OECN_TESTING
Remove-Item Env:OECN_TEST_DB
```

真实启动器测试会使用 8877，运行前必须与其他本机验收协调，确保端口空闲；默认测试不打断已运行的实例。正式多机/公网运行仍需单独评审 HTTPS、安全运行时、生产 WSGI/ASGI 服务、PostgreSQL 迁移、恶意文件检测、备份策略、日志监控及真实邮件服务，不能直接将本机开发服务接到原外网隧道。

端口已协调空闲时，可额外设置 `$env:OECN_LIVE_LAUNCHER_TESTS = '1'` 再运行上述测试；结束后用 `Remove-Item Env:OECN_LIVE_LAUNCHER_TESTS` 清除。该测试创建临时独立数据库，验证双启同实例、未知监听器不会被接管、错误数据目录不能停其他实例、重启及在线停止备份后启动还原库；不使用或修改真实 `var/app.sqlite3`。

2026-09-08 最终实测：启用真实启动器测试后共 11 项全部通过，无跳过，运行 12.524 秒；测试结束已确认 8877 没有遗留监听。验收中曾发现 Windows 解释器退出前日志仍占用的关停竞态，已用只读进程等待句柄修复并重新实测通过。

# Windows Server 部署步骤

适用方案：**单台 Windows Server、IIS HTTPS + Waitress、SQLite 小范围试运行**。当前已升级到 Django **5.2.18 LTS**，生产依赖锁定在 `requirements-production.lock`。先在服务器完成以下验收，再开放客户访问。多进程、多台服务器或高频并发写入需要先改造数据库锁与备份，并迁移 PostgreSQL。

**当前发布关卡尚未全部通过。** 本次部署相关 30 项回归、生产边界和真实 PDF 检查通过，但全量回归中的 16 个失败用例在旧版 Django 上也复现；页面断言、翻译覆盖及历史演示基线仍需逐项处理。详见 `docs/reviews/2026-10-09-django-upgrade.md`。本文用于准备和验收服务器，不代表现在就可以跳过验收直接开放正式客户。

用户提供的服务器截图已确认：**Windows Server 2012 R2 Datacenter、Intel Xeon E3-1220 v6、64 GB 内存、64 位系统**。本指南后续命令适用于 **Windows Server 2022/2025 新环境**，不能直接作为当前 2012 R2 的完整部署方案。

合同 PDF 使用 Playwright/Chromium，[官方 Windows Server 最低支持版本是 2019](https://playwright.dev/python/docs/intro)。2012 R2 不在该运行环境的支持范围内。Windows Server 2012 R2 的扩展支持已于 2023-10-10 结束，即使另外购买了 ESU，第三年的安全更新也将在 2026-10-13 结束；见 [Microsoft 生命周期说明](https://learn.microsoft.com/en-us/lifecycle/products/windows-server-2012-r2)。截图不能确认是否购买了 ESU。

本文使用 64 位 Python 3.13、管理员 PowerShell，运行账号为本机普通用户 `oecnsvc`。服务器应保持开机并同步系统时间；现有 64 GB 内存无需为了首期小范围试运行额外扩容，但 CPU、磁盘和合同渲染的实际容量仍须实测。

## 0. 先安排系统迁移

1. 盘点 2012 R2 上已有的网站、数据库、共享目录、计划任务、证书及其他业务；保存可恢复的系统/数据备份。不要仅凭截图直接重装。
2. 推荐准备独立的 Windows Server 2022/2025 目标环境，先验证应用再切换域名。若使用现有物理硬件，先核对新系统的设备/存储驱动、授权和现有业务迁移要求，再安排维护窗口。
3. 新环境按第 1–8 节安装；已有 OECN 业务数据按第 10 节从校验归档恢复，没有业务数据则按第 6 节初始化。域名和证书在目标环境先验证，验收通过后再切换解析。
4. 完成第 9 节业务验收、备份恢复演练并处理现有回归失败后开放客户。保留原环境及备份供迁移核对；后续停用由运维安排。

当前 Django 5.2.18 升级和部署文件可以继续使用。单独安装 Python/IIS 不会让 2012 R2 获得当前合同浏览器的官方支持；若必须长期保留旧系统，需要另行设计受支持的新系统后端部署方案，不能把本指南的全套组件原样搬到旧系统。

## 1. 准备域名、证书和邮件

准备以下真实值，不要直接使用示例值：

- 域名，例如 `trade.your-company.com`，DNS A 记录指向服务器；配置了 AAAA 就必须同时具备可用的 IPv6 访问链路。
- 对应域名的受信任 TLS 证书及私钥/PFX、续期方式和到期提醒。
- SMTP 主机、端口、授权密码、发件人，完成邮件服务商要求的发件域名验证和 SPF/DKIM 等设置。注册验证码需要真实 SMTP。
- 服务器登录与专用运维账号；运行账号不能加入 Administrators。
- 决定使用全新正式数据库，还是迁移已有业务数据。不要把开发数据库、测试客户和真实客户混在一起。

云安全组和 Windows 防火墙允许 80/443；RDP 仅允许运维来源。**不要向外开放 8877、8878**。8877 是本地试运行端口，生产 Waitress 固定监听 `127.0.0.1:8878`。

## 2. 安装服务器组件

先更新 Windows，再在管理员 PowerShell 安装 IIS：

```powershell
Install-WindowsFeature Web-Server,Web-Static-Content,Web-Default-Doc,Web-Http-Errors,Web-Http-Logging,Web-Request-Monitor,Web-Filtering,Web-Mgmt-Console -IncludeManagementTools
```

从官方安装 64 位 [Python 3.13.16](https://www.python.org/downloads/release/python-31316/)，为所有用户安装到 `C:\Python313`，安装后执行 `C:\Python313\python.exe --version`。这是核对时该系列最新的 Windows 安装器版本。本次本地回归环境为 Python 3.12.8，**服务器 Python 3.13 的实际兼容性仍需运行下方回归和完整业务验收**。Python 3.12 的新安全补丁已转为源码发布，不建议新服务器直接沿用开发机旧安装器；详见 [Python 官方说明](https://www.python.org/downloads/release/python-31215/)。

安装 [IIS URL Rewrite](https://www.iis.net/downloads/microsoft/url-rewrite) 和 [Application Request Routing 3](https://www.iis.net/downloads/microsoft/application-request-routing)。不要安装已停止维护的 Web Platform Installer 来获取组件。

IIS 管理器选中服务器 → Application Request Routing Cache → Server Proxy Settings：

1. 勾选 **Enable proxy**。
2. 超时设为 **120 秒**，给最长 60 秒的合同渲染留出余量。
3. 启用 **Preserve host header**，让后端收到真实域名；可以使用下面的命令。
4. URL Rewrite → View Server Variables，添加 `HTTP_X_FORWARDED_PROTO` 和 `HTTP_X_FORWARDED_FOR`，允许站点覆盖这两个变量。

```powershell
& "$env:windir\System32\inetsrv\appcmd.exe" set config -section:system.webServer/proxy /enabled:true /preserveHostHeader:true /timeout:00:02:00 /commit:apphost
```

代理只信任同机 IIS。若以后增加 CDN 或负载均衡，需要重新审核客户端 IP 信任链；当前登录/验证码限流按实际直连 IIS 的客户端地址执行。

## 3. 创建账号、目录和权限

管理员 PowerShell：

```powershell
$servicePassword = Read-Host '设置 oecnsvc 的随机长密码' -AsSecureString
New-LocalUser -Name 'oecnsvc' -Password $servicePassword -Description 'OECN backend account'

$project = 'C:\OECN\app'
$privateRoot = 'C:\ProgramData\OECN'
$publicRoot = 'C:\inetpub\oecn-public'
$serviceUser = "$env:COMPUTERNAME\oecnsvc"
New-Item -ItemType Directory -Path $project,$privateRoot,"$privateRoot\data","$privateRoot\backups","$privateRoot\browsers",$publicRoot -Force

# 专有目录先取消继承，仅 SYSTEM、Administrators 和明确授权的账号可访问。
icacls $privateRoot /inheritance:r
icacls $privateRoot /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "${serviceUser}:(OI)(CI)RX"
icacls "$privateRoot\data" /grant:r "${serviceUser}:(OI)(CI)M"
```

在 `secpol.msc` → Local Policies → User Rights Assignment 给 `oecnsvc` 授予 **Log on as a batch job**。域策略如限制该权限，应在域策略中配置；账号密码轮换后同步更新后面的计划任务凭据。

目录用途：

| 目录 | 用途 | 服务账号权限 | IIS 站点权限 |
| --- | --- | --- | --- |
| `C:\OECN\app` | 程序、虚拟环境 | 读取/执行 | 无需访问 |
| `C:\ProgramData\OECN\production.json` | SMTP 等私有配置 | 读取 | 无需访问 |
| `C:\ProgramData\OECN\data` | 数据库、密钥、附件、日志、临时上传 | 修改 | 无需访问 |
| `C:\ProgramData\OECN\browsers` | 合同渲染浏览器 | 读取/执行 | 无需访问 |
| `C:\ProgramData\OECN\backups` | 私有备份 | 运维账号写入 | 无需访问 |
| `C:\inetpub\oecn-public` | `web.config` 和收集后的 `static` | 运行时无需写入 | 读取 |

**IIS 的物理目录只能是 `$publicRoot`，不能是项目目录或私有目录。** 不创建 `private-media`、数据目录或备份目录的虚拟目录。父目录中已有额外授权时，用 `icacls` 逐项检查并移除不应有的授权；此处不批量修改其他站点目录。

## 4. 上传本次完整代码并安装依赖

把当前 `oecn-system` 应用的代码复制到 `$project`。本次页面存在尚未提交的新文件，要一并发布；只复制 Git 已跟踪文件会丢失 `workflow.css`、`workflow-ui.js` 和新增资源。使用确定版本的发布包，并记录发布包的 SHA-256。

发布包排除 `.venv`、`var`、`backups`、私有配置、`*.sqlite3*`、`__pycache__`、浏览器截图/回归报告及 `docs/reviews`/`docs/manuals/build` 等生成产物。使用全新服务器环境，不复制开发机虚拟环境。为历史合同渲染保留 `templates/contracts`、`tools/render_contract_pdf.py` 及完整字体/静态资源。

```powershell
Set-Location $project
C:\Python313\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-production.lock
if ($LASTEXITCODE -ne 0) { throw '依赖安装失败' }
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m django --version

$env:PLAYWRIGHT_BROWSERS_PATH = "$privateRoot\browsers"
.\.venv\Scripts\python.exe -m playwright install chromium
if ($LASTEXITCODE -ne 0) { throw '合同浏览器安装失败' }
```

合同 PDF 在独立的无脚本浏览器中渲染，禁止外部网络资源。Chromium 版本必须与锁定的 Playwright 对应；升级 Playwright 后重新安装浏览器。在 Windows 字体设置中确认有微软雅黑等中英文字体，必要时选择“为所有用户安装”；用包含真实中文名称的测试合同检查显示效果。

上传完成后给服务账号项目读取/执行权限，IIS 只读取公共目录：

```powershell
icacls $project /inheritance:r
icacls $project /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "${serviceUser}:(OI)(CI)RX"
icacls $publicRoot /inheritance:r
icacls $publicRoot /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' 'IIS_IUSRS:(OI)(CI)RX'
```

### 服务器运行时兼容性检查

在尚未开放客户访问时，用临时数据库先跑后端和部署回归；不会使用正式库：

```powershell
$env:OECN_TEST_DB = Join-Path $env:TEMP ('oecn-server-check-' + [guid]::NewGuid().ToString('N') + '.sqlite3')
.\.venv\Scripts\python.exe manage.py test accounts trading documents events tests.test_production tests.test_backup tests.test_concurrency tests.test_local_load tests.test_isolation.IsolationTests.test_configuration_is_private_by_default --noinput
if ($LASTEXITCODE -ne 0) { throw '服务器运行时回归失败，不要继续上线' }
Remove-Item Env:OECN_TEST_DB
```

这些检查不发送真实邮件，也不占用本地试运行的 8877。服务器还须执行第 9 节的浏览器和完整业务验收。

## 5. 写入私有配置和密钥

```powershell
$config = "$privateRoot\production.json"
Copy-Item -LiteralPath "$project\deploy\windows\production.example.json" -Destination $config
notepad $config
```

替换真实域名、SMTP 主机/账号/授权密码/发件人；路径按本文保持不变。默认是 587 + STARTTLS；若邮件服务商要求 465 + SSL，改 `OECN_SMTP_PORT` 为 `"465"`、`OECN_SMTP_TLS` 为 `"0"`、`OECN_SMTP_SSL` 为 `"1"`。JSON 值全部为字符串，反斜杠写为 `\\`。不要把真实配置保存到仓库。

配置模板中的 `REPLACE_ME` 会阻止启动；本地固定验证码模式同样会被生产配置拒绝。密钥只生成一次并直接写入文件，不打印：

```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; import secrets; p=Path(r'C:\ProgramData\OECN\data\secret.key'); f=p.open('x',encoding='ascii'); f.write(secrets.token_urlsafe(64)); f.close()"
```

若迁移已有数据，先执行第 10 节恢复步骤；恢复工具会生成新密钥，就不再执行这条生成命令。不要覆盖原密钥。私有配置只给管理员、SYSTEM 和运行账号读取；数据目录中的密钥继承其私有 ACL。

## 6. 建库、管理员和静态资源

下列命令通过同一个私有配置运行。全新数据库：

```powershell
.\.venv\Scripts\python.exe tools\production.py --config $config migrate --noinput
if ($LASTEXITCODE -ne 0) { throw '数据库迁移失败' }
.\.venv\Scripts\python.exe tools\production.py --config $config seed_products
.\.venv\Scripts\python.exe tools\production.py --config $config createsuperuser
```

管理员邮箱和至少 12 位密码由操作者交互输入；没有默认管理员密码。已有数据库通常已经有管理员，不必重复创建。`seed_products` 只补缺少的五个已知型号，不覆盖管理员编辑；上线前仍要在页面确认产品参数、销售资料、合同方案和公司信息。

管理员收集静态资源并检查：

```powershell
.\.venv\Scripts\python.exe tools\production.py --config $config collectstatic --noinput
if ($LASTEXITCODE -ne 0) { throw '静态资源收集失败' }
.\.venv\Scripts\python.exe tools\production.py --config $config check --deploy --fail-level ERROR
if ($LASTEXITCODE -ne 0) { throw '生产检查失败' }
.\.venv\Scripts\python.exe tools\production.py --config $config migrate --check
```

预期没有错误；保留 `security.W005` 和 `security.W021` 两条提示，因为首期 HSTS 为 3600 秒，未覆盖子域名、未申请浏览器预加载。确认所有子域名永久使用 HTTPS 后再评估这两项；不要为消除提示贸然启用。

## 7. 配置 IIS 站点和 HTTPS

```powershell
Copy-Item -LiteralPath "$project\deploy\windows\web.config" -Destination "$publicRoot\web.config"
```

IIS 管理器：

1. 新建应用程序池 `OECN`，.NET CLR 选择 **No Managed Code**，集成模式。
2. 新建站点 `OECN`，应用程序池选 `OECN`，物理路径为 `C:\inetpub\oecn-public`。
3. 添加 HTTP 80 绑定，主机名填写真实域名；添加 HTTPS 443 绑定，同一主机名、正确证书，并勾选 SNI。
4. 导入完整证书链，配置自动续期或明确的续期任务和提醒。使用组织现有证书方案；若使用 ACME 工具，采用 DNS 验证或适配 HTTPS 重定向的站点验证方式。
5. ARR 保留 Host；站点规则覆盖代理协议和来源地址，丢弃客户端伪造代理头的影响。不要把示例改为信任任意代理。
6. 站点 **Logging → Select Fields**：取消 `URI Stem`、`URI Query` 和 `Referer`；只保留时间、方法、客户端 IP、状态、子状态、耗时等排障字段。邀请码可能在 URL 路径中。关闭此站点的 Failed Request Tracing，避免保存完整邀请链接/请求头；不要启用请求正文记录。

`web.config` 将 HTTP 转到 HTTPS；`/static/` 由 IIS 直接提供，其余路径代理到 Waitress，保留应用返回的 401/403/404 JSON。请求总大小上限为 12 MiB，应用对单个 PDF/JPG/PNG 仍限制为 10 MiB。

## 8. 先前台验证，再注册开机任务

先以服务账号打开 PowerShell（首次需要建立用户配置目录）：

```powershell
runas /user:$serviceUser "powershell.exe -NoProfile"
```

在该窗口执行：

```powershell
Set-Location C:\OECN\app
.\.venv\Scripts\python.exe tools\production.py --config C:\ProgramData\OECN\production.json serve
```

另一个窗口测试后端；以下请求仅在服务器本机执行，模拟 IIS：

```powershell
$domain = '替换为真实域名'
curl.exe -i http://127.0.0.1:8878/health/ -H "Host: $domain" -H 'X-Forwarded-Proto: https' -H 'X-Forwarded-For: 127.0.0.1'
curl.exe -I "https://$domain/app/login/"
curl.exe -I "http://$domain/app/login/"
```

后端健康检查应为 200，公网 HTTPS 登录页为 200，HTTP 跳转为 301；HTTPS 页面带 HSTS、CSP 和 `Cache-Control: no-store`。`/health/` 只验证服务存活，**不代表数据库、SMTP、合同渲染可用**。

通过后，Ctrl+C 关闭前台后端，再在管理员窗口注册原生计划任务。无需额外服务包装器：

```powershell
$credential = Get-Credential -UserName $serviceUser -Message '输入 oecnsvc 账号密码'
$action = New-ScheduledTaskAction -Execute "$project\.venv\Scripts\python.exe" -Argument "`"$project\tools\production.py`" --config `"$config`" serve" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'OECN Backend' -Action $action -Trigger $trigger -Settings $settings -User $credential.UserName -Password $credential.GetNetworkCredential().Password -RunLevel Limited
Remove-Variable credential
Start-ScheduledTask -TaskName 'OECN Backend'
Get-ScheduledTask -TaskName 'OECN Backend'
Get-NetTCPConnection -LocalPort 8878 -State Listen
```

必须看到任务为 Running、监听地址为 `127.0.0.1`。不要省略无限执行时间，否则计划任务默认会在数天后停止长期服务。重启服务器后再次确认无需人工登录即可访问。任务失败超过三次后需要运维处理，不依赖无限重启掩盖错误。

日常启停：

```powershell
Stop-ScheduledTask -TaskName 'OECN Backend'
Start-ScheduledTask -TaskName 'OECN Backend'
Get-ScheduledTaskInfo -TaskName 'OECN Backend'
```

## 9. 上线前的完整验收

使用专门验收账号和测试合同；涉及邮件会向填写的测试邮箱真实发送，应选择自己可控邮箱。完成后删除/停用验收账号，不使用默认密码：

1. 域名 HTTPS、证书链、续期提醒、HTTP 重定向；首页图片/字体/脚本无 404；桌面和手机登录可用。
2. 新客户注册：验证码送达、输入错误码会失败、刷新/重启后限流有效、本地 `111111` 不具有特殊效力。
3. 管理员登录、创建销售并关联企业；客户完善资料、上传证明、提交审核，管理员审核通过并分配销售。
4. 客户询价 → 销售报价 → 客户接受 → 订单 → 合同预览/生成 PDF → 上传/确认合同版本 → 核对执行；中文、签章、分页和字体正确。再验定向订单路径。
5. 第二家企业不能读取第一家的资料、订单和文件；未登录下载返回 401；已登录但越权返回 403/404；合同预览仍只对有权限的账号开放。
6. 安全 Cookie 在 HTTPS 下具有 Secure/HttpOnly/SameSite；修改请求缺少 CSRF 会失败；提交表单不出现重定向循环。
7. 从外部机器确认 8878 不可连接；访问 `/private-media/`、`/never-public-media/`、`/production.json`、`/secret.key`、`/app.sqlite3`、`/backups/` 均不能获取私有文件；站点没有私有虚拟目录。
8. 同时用几位销售/客户提交操作，检查是否出现 `database is locked`、500 或重复成交。SQLite 一个写事务包含部分文件处理/邮件发送，不能凭用户总数承诺并发容量；负载不满足时先改数据库，不增加 Waitress 进程。
9. 以运行账号验证 PDF 渲染；管理员安装成功不等于服务账号可以启动浏览器。
10. 完成一次备份和恢复演练，核对附件、订单和企业隔离；重启服务器再次验收登录/生成合同。

注册验证码已走 SMTP；其他合同/业务通知目前主要是站内通知，历史 `TestMail` 不是实际外发邮件。若上线要求自动发送合同提醒/邀请邮件，需要另做这一功能，不应把 SMTP 配置完成视为全部邮件功能已上线。

Chatwoot 客服为可选项，既有本地内网地址在服务器上可能不可达。未配置时保持默认关闭；启用前按 `docs/chatwoot.md` 将配置保存至生产数据目录的私有 `chatwoot.json`，验证服务器到客服服务的连接，不向浏览器暴露 token。

## 10. 备份、恢复和数据迁移

### 手动备份

在管理员 PowerShell 执行；脚本临时禁用后端任务、停止监听、调用现有一致性备份工具，完成/失败后恢复任务启用状态，并仅在原本运行时重新启动：

```powershell
& "$project\deploy\windows\backup.ps1" -Project $project -Config $config
if (-not $?) { throw '备份失败，查看错误后再继续' }
Get-ScheduledTask -TaskName 'OECN Backend'
```

归档位于 `C:\ProgramData\OECN\backups`，含数据库、已登记附件和大小/SHA-256 清单；**不含密钥、SMTP 配置、代码、浏览器和 Chatwoot 配置**。备份过程验证数据库完整性和附件哈希。不要仅复制在线 SQLite 文件，数据库与附件必须一起备份。备份脚本可能造成短时服务中断，应安排维护窗口。

备份本身包含业务信息和密码摘要，目录仅限管理员/SYSTEM/指定运维账号。还需把归档通过加密链路复制至异地受限存储，并对异地备份启用静态加密和访问审计。建议每天一份、至少保留 30 天，按实际业务调整；**本仓库没有替你开通异地存储，也不会自动删除旧备份**。记录成功时间、体积、哈希和异地复制结果，设置超过 24 小时没有成功备份的提醒。

### 每日备份任务

先手动运行一次确认成功，再注册 SYSTEM 每日任务；SYSTEM 不参与 Web 服务，只用于控制任务和读取备份：

```powershell
$backupArgs = "-NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File `"$project\deploy\windows\backup.ps1`" -Project `"$project`" -Config `"$config`""
$backupAction = New-ScheduledTaskAction -Execute "$env:windir\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument $backupArgs -WorkingDirectory $project
$backupTrigger = New-ScheduledTaskTrigger -Daily -At '03:00'
$backupSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'OECN Backup' -Action $backupAction -Trigger $backupTrigger -Settings $backupSettings -User 'SYSTEM' -RunLevel Highest
```

若脚本来自下载的发布包且被 Windows 标记为来自互联网，审查内容后仅对该脚本执行 `Unblock-File -LiteralPath "$project\deploy\windows\backup.ps1"`；不降低全局执行策略。设置异地复制任务与备份成功后的衔接；定期检查 `Get-ScheduledTaskInfo -TaskName 'OECN Backup'` 的 LastTaskResult。

### 恢复或迁移已有业务数据

从开发机迁移时，先用开发机 `tools/backup.py` 创建经过校验的归档，确认归档中没有不应进入正式环境的测试数据。服务器恢复到**全新目录**，不覆盖当前数据：

首次部署尚未注册后端任务时，跳过下方的 Disable/Stop 命令；恢复并修改配置后回到第 6 节继续初始化，不需要预先创建任务。

```powershell
Disable-ScheduledTask -TaskName 'OECN Backend'
Stop-ScheduledTask -TaskName 'OECN Backend'
# 确认 8878 已无监听，再继续。
Get-NetTCPConnection -LocalPort 8878 -State Listen -ErrorAction SilentlyContinue

$restored = 'C:\ProgramData\OECN\data-restored-20261009'
.\.venv\Scripts\python.exe tools\restore.py 'C:\ProgramData\OECN\backups\实际备份.zip' --destination $restored
if ($LASTEXITCODE -ne 0) { throw '恢复失败，不要切换目录' }
icacls $restored /grant:r "${serviceUser}:(OI)(CI)M"
notepad $config
```

在配置中把 `OECN_VAR_DIR` 改为恢复目录；`OECN_BROWSER_DIR` 保持原来的私有浏览器目录不变。恢复工具生成新密钥，所有旧会话失效、账号密码保留。按原配置重新放置私有 Chatwoot 设置（如有）。原始数据目录和原归档保留。

```powershell
.\.venv\Scripts\python.exe tools\production.py --config $config migrate --noinput
.\.venv\Scripts\python.exe tools\production.py --config $config check --deploy --fail-level ERROR
Enable-ScheduledTask -TaskName 'OECN Backend'
Start-ScheduledTask -TaskName 'OECN Backend'
```

核对订单数量、合同当前版本/历史版本、原附件字节、跨企业权限和重新登录。恢复/迁移失败时不要把未经验证的目录投入服务。

## 11. 后续升级与回滚

1. 在独立验收环境安装新发布包，运行回归，记录 Django/Playwright 版本和迁移计划。
2. 生产维护窗口：暂停每日备份任务，禁用并停止后端任务，确认 8878 无监听；使用 `backup.ps1` 创建升级前归档。任务原本禁用时脚本不会启用它。
3. 保留旧代码和旧配置的私有副本；用新代码创建全新虚拟环境，安装锁定依赖；Playwright 更新时安装对应浏览器。避免只复制部分 JS/CSS。
4. 运行生产 `check --deploy`，查看 `showmigrations --plan`，备份成功后执行 `migrate --noinput`、`collectstatic --noinput`。
5. 前台启动、验收健康检查/登录/订单/合同；再重新启用后端和备份任务。
6. 失败即停止新后端。**仅当数据库迁移向后兼容时才切回旧代码**；否则使用升级前归档恢复到新私有目录，切回旧代码及相应数据目录，然后验证。不要对当前数据目录做覆盖式解压。

本次 Django 5.2.17 → 5.2.18 是 LTS 安全补丁；仍必须有备份和回归结果。发生上线后的业务写入再回滚数据库会丢失这些新数据，需要先保存新备份并由业务负责人决定恢复时间点。

## 12. 日志、故障和上线交接

应用日志在数据目录 `logs\application.log`，每个文件 5 MiB，保留 5 个轮转文件；只记录时间、级别、模块、状态和异常类型，不记录邀请 URL、表单正文或异常消息。定位详细业务错误优先看站内审计和返回的错误类型，用脱敏数据在独立环境重现。不要在生产环境打开 DEBUG。

| 症状 | 优先检查 |
| --- | --- |
| IIS 500.19 / 500.50 | ARR/Rewrite 是否安装、两个代理变量是否允许设置、web.config 是否有效 |
| 502 / 连接后端失败 | `OECN Backend` 状态、8878 监听、计划任务账号权限/密码、未应用迁移 |
| 400 / 登录 CSRF 失败 | IIS 是否保留真实 Host、配置域名是否匹配、HTTPS 和代理协议 |
| 不断跳转 HTTPS | IIS 是否覆盖 X-Forwarded-Proto、Waitress 是否按本文信任 loopback |
| 静态资源 404 | collectstatic 目标、IIS 物理目录和静态 MIME 映射 |
| PDF 生成失败 | 服务账号浏览器读取/执行权限、对应 Chromium、字体、可用内存 |
| 注册邮件 503 | SMTP 凭据、TLS/SSL、端口出口、服务商拒绝/限额；勿公开打印授权密码 |
| database is locked | 并发写入、长事务；保持单后端，评估锁改造和 PostgreSQL |
| 备份失败 | 附件是否缺失/损坏、磁盘容量、任务权限和维护锁；不可把失败包当备份 |

上线交接记录：真实域名、证书续期负责人、运行/备份任务负责人、发布包哈希、生产检查结果、上述业务验收结果、备份和异地复制位置、最近一次恢复演练结果。监控公网 `/health/` 的可用性，并另行监控磁盘、证书到期、500/502、任务退出和备份新鲜度。

## 官方依据

- [Django 5.2.18 发布说明](https://docs.djangoproject.com/en/5.2/releases/5.2.18/) 与 [Django 部署检查清单](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)。
- [Waitress 官方说明](https://docs.pylonsproject.org/projects/waitress/en/latest/) 与 [代理参数](https://docs.pylonsproject.org/projects/waitress/en/latest/arguments.html)。
- [Microsoft：IIS ARR 反向代理](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/reverse-proxy-with-url-rewrite-v2-and-application-request-routing)、[设置代理请求头](https://learn.microsoft.com/en-us/iis/extensions/url-rewrite-module/setting-http-request-headers-and-iis-server-variables)、[计划任务设置](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasksettingsset?view=windowsserver2025-ps)。
- [Playwright 安装与系统要求](https://playwright.dev/python/docs/intro) 与 [浏览器安装](https://playwright.dev/python/docs/browsers)。

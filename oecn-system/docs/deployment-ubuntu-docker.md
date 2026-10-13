# 在另一台 Ubuntu 服务器上通过 Docker 部署

本手册的 Bash 命令全部在目标 Ubuntu 服务器的 SSH 终端执行，源码直接从 GitHub 标签获取；Windows 电脑可用于 SSH 连接及 GitHub 登录的浏览器授权。默认部署目录 `/opt/oecn/repo/oecn-system`，持久数据目录 `/srv/oecn`，示例域名 `trade.example.com`。请将域名、服务器 IP、SSH 用户和邮箱替换为实际值；遇到错误先处理，再执行下一步。

使用 Django 5.2.18、Waitress、Caddy 和 SQLite，一个应用容器。镜像包括 Chromium 与中文字体，生成合同 PDF 无需在服务器另外安装 Chrome、Python 或 Django。适合单机小范围上线；多实例或持续大量并发写入需要先改造 PostgreSQL、锁和备份。

## 1. 连接目标服务器并检查环境

在 Windows PowerShell 连接，`ubuntu` 替换为你的 SSH 用户：

```powershell
ssh ubuntu@服务器公网IP
```

以下命令开始都在这台 Ubuntu 服务器执行：

```bash
cat /etc/os-release
uname -m
sudo docker version
sudo docker info --format '{{.OSType}} {{json .SecurityOptions}}'
sudo docker compose version
sudo systemctl enable --now docker
sudo ss -ltnp '( sport = :80 or sport = :443 or sport = :8878 )'
df -h / /srv
```

需使用受支持的 Ubuntu、Compose 插件 2.20+ 和普通系统级 Docker Engine（输出 `linux`，无 `rootless`），CPU 为 x86_64 或 aarch64。预留数 GB 镜像空间以及业务数据和备份空间。此配置使用 Linux `host` 网络：Caddy 监听服务器 80/443，应用只监听 `127.0.0.1:8878`。若已有网站占用这些端口，先安排接入已有代理或独立服务器，不能直接同时启动。

Docker 已安装，只有 `docker compose` 不存在时，按 Docker 官方仓库安装插件：

```bash
sudo apt-get update
sudo apt-get install -y docker-compose-plugin
sudo docker compose version
```

如果提示找不到该包，先按照 [Docker 官方 Ubuntu 安装说明](https://docs.docker.com/engine/install/ubuntu/#install-using-the-repository) 配置 apt 仓库，再安装插件。不要用旧的 `docker-compose` 命令替代。

安装 Git 和 GitHub CLI，并创建代码目录（后续克隆以 SSH 用户执行）：

```bash
sudo apt-get update
sudo apt-get install -y git gh curl nano
sudo install -d -m 755 -o "$USER" -g "$(id -gn)" /opt/oecn
```

## 2. 从 GitHub 获取 v1.0.0

在这台 Ubuntu 的 SSH 终端登录 GitHub CLI；网页登录的地址和验证码可以在你自己的电脑浏览器中完成：

```bash
gh auth login --hostname github.com --git-protocol https --web
```

随后获取固定标签，避免部署过程中主分支变化：

```bash
gh repo clone luf583364/DHE-Juxitang-International /opt/oecn/repo -- --branch v1.0.0 --single-branch --depth 1
cd /opt/oecn/repo/oecn-system
git describe --tags --exact-match
ls Dockerfile compose.yaml deploy/docker/Caddyfile
```

版本检查应输出 `v1.0.0`。完整 Git 仓库位于 `/opt/oecn/repo`，Docker 应用位于其 `oecn-system` 子目录；在该子目录执行所有 Compose 命令。固定标签会处于 detached HEAD，这是部署固定版本的正常状态。参见 [GitHub CLI 克隆说明](https://cli.github.com/manual/gh_repo_clone)。

真实生产 JSON、密钥、数据库和附件不在仓库中，按第 4 节在服务器配置；无需上传本地虚拟环境或 ZIP。服务器若已有此目录，先检查已有内容和版本，不要覆盖现有工作目录。

## 3. 配置域名和网络

在域名 DNS 管理中，将实际域名的 A 记录指向这台服务器的公网 IP。若配置了 AAAA 记录，也必须指向可访问这台服务器的 IPv6 地址。首次部署先使用直接 DNS 解析。

云服务器安全组/边界防火墙允许入站 TCP 80、443，SSH 管理端口只对管理来源开放；应用端口 8878 保持仅回环。若 UFW 已启用，保留现有 SSH 规则并增加：

```bash
sudo ufw status
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
```

这两条不会启用 UFW。证书申请需要域名解析、80/443 入站和服务器到证书机构的出站连接；SMTP 服务端口也需允许出站。Caddy 会自动申请和续期 HTTPS 证书，无需再安装 Certbot。参见 [Caddy 自动 HTTPS](https://caddyserver.com/docs/automatic-https)。

## 4. 创建持久目录和生产配置

```bash
cd /opt/oecn/repo/oecn-system
sudo install -d -m 700 /srv/oecn /srv/oecn/config /srv/oecn/data \
  /srv/oecn/backups /srv/oecn/caddy-data /srv/oecn/caddy-config
sudo install -d -m 755 /srv/oecn/static
sudo chown 10001:10001 /srv/oecn/data /srv/oecn/backups /srv/oecn/static

cp .env.example .env
nano .env
sudo install -o 10001 -g 10001 -m 600 deploy/docker/production.example.json \
  /srv/oecn/config/production.json
sudoedit /srv/oecn/config/production.json
```

`.env` 只填写实际域名和接收证书通知的邮箱：

```dotenv
OECN_HOST=trade.example.com
OECN_ACME_EMAIL=admin@example.com
```

私有 JSON 中的 `OECN_HOST` 必须与 `.env` 相同；填写真实 SMTP 服务地址、用户名、授权码/密码和发件地址。容器路径保持样例值：

暂时关闭邮件时，将 `OECN_REGISTRATION_EMAIL_MODE` 设为 `disabled`，无需填写 SMTP 字段；自助注册同时暂停，已有账号登录和管理员手工分享邀请链接不受影响。下面展示启用 SMTP 的配置；Docker 配置样例默认使用 `disabled`。

```json
{
  "OECN_HOST": "trade.example.com",
  "OECN_VAR_DIR": "/var/lib/oecn",
  "OECN_STATIC_ROOT": "/public/static",
  "OECN_BROWSER_DIR": "/opt/browsers",
  "OECN_REGISTRATION_EMAIL_MODE": "smtp",
  "OECN_SMTP_HOST": "smtp.example.com",
  "OECN_SMTP_PORT": "587",
  "OECN_SMTP_USER": "实际SMTP用户名",
  "OECN_SMTP_PASSWORD": "实际SMTP授权码或密码",
  "OECN_SMTP_FROM": "trade@example.com",
  "OECN_SMTP_TLS": "1",
  "OECN_SMTP_SSL": "0"
}
```

587 通常使用 STARTTLS，按上面的 TLS=1/SSL=0 设置；465 隐式 TLS 则改 PORT=465/TLS=0/SSL=1，最终以邮箱服务商配置为准。不要使用本地固定验证码模式。JSON 中反斜杠、双引号需按 JSON 规则转义；密码文件仅在服务器填写。

| 宿主机路径 | 内容 |
| --- | --- |
| `/opt/oecn/repo/oecn-system` | 代码和 Compose，更新时替换 |
| `/srv/oecn/config/production.json` | 域名及 SMTP 私有配置，只读挂入应用 |
| `/srv/oecn/data` | SQLite、密钥、私有附件、日志及临时文件 |
| `/srv/oecn/static` | 收集后的公开静态资源，Caddy 只读访问 |
| `/srv/oecn/backups` | 包含数据库及附件的校验备份 ZIP |
| `/srv/oecn/caddy-data`、`caddy-config` | HTTPS 证书及 Caddy 状态 |

替换容器和代码不会删除这些宿主机目录。不要把 `/srv/oecn` 设置成网站文件根目录，也不要让 Caddy 挂载私有数据。

## 5. 构建并初始化

```bash
sudo docker compose config --quiet
sudo docker compose build --pull app
sudo docker compose pull caddy
sudo docker compose run --rm --no-deps caddy \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

首次构建需要下载 Python 依赖、Linux 浏览器和系统库，耐心等待完成。下载失败时处理服务器网络或正规镜像源，再重新执行；不要跳过 Chromium 安装。

**全新安装**，只执行一次密钥创建命令：

```bash
sudo docker compose run --rm --no-deps -T --entrypoint python app - <<'PY'
import secrets
from pathlib import Path
key = Path('/var/lib/oecn/secret.key')
with key.open('x', encoding='ascii') as handle:
    handle.write(secrets.token_urlsafe(64))
key.chmod(0o600)
print('secret.key created.')
PY
```

已有密钥时跳过此命令；它使用独占创建，不覆盖已有密钥。**如果要保留电脑上已有的业务数据**，先用原系统的 `tools/backup.py` 生成校验 ZIP，上传到服务器私有目录，然后执行第 9 节恢复步骤，再继续下面的迁移；不要创建空库后当作原数据已迁移。

```bash
sudo docker compose run --rm --no-deps app check --deploy --fail-level ERROR
sudo docker compose run --rm --no-deps app migrate --noinput
sudo docker compose run --rm --no-deps app seed_products
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose run --rm --no-deps app createsuperuser
```

管理员邮箱和密码交互输入，没有默认密码；已有管理员时跳过 `createsuperuser`。`seed_products` 只补缺少的型号，不覆盖现有产品。检查可能输出 `security.W005`、`security.W021`：当前 HSTS 只覆盖本域名、不加入 preload，是已选择的设置；其它警告或错误应先处理。

## 6. 启动并验证 HTTPS

```bash
sudo docker compose up -d --wait --wait-timeout 180
sudo docker compose ps
sudo docker compose logs --tail=80 app caddy

curl -I http://trade.example.com/
curl -fsS https://trade.example.com/health/
curl -I https://trade.example.com/static/js/workspace.js
curl -sS -D - -o /dev/null https://trade.example.com/app/api/session/
```

域名替换成实际值。预期：app 为 healthy、Caddy 为 running；HTTP 跳转到 HTTPS；health 返回 status=ok；静态文件 200；会话 Cookie 带 Secure、HttpOnly、SameSite=Strict。证书申请可能晚于容器启动完成，若尚未可用查看 Caddy 日志并核对 DNS/端口。不要通过忽略证书校验来完成生产验收。

使用自己的电脑浏览器访问 `https://trade.example.com/` 和 `https://trade.example.com/app/`。只通过实际 HTTPS 域名操作，不用服务器 IP 或 `http://IP:8878` 登录。

health 仅证明进程能够响应，继续验证 PDF：

```bash
sudo docker compose run --rm --no-deps app shell -c \
"import subprocess,sys; r=subprocess.run([sys.executable,'tools/render_contract_pdf.py'],input='<html><body>合同 PDF 测试</body></html>'.encode('utf-8'),capture_output=True,timeout=60,check=True); assert r.stdout.startswith(b'%PDF-'); print('PDF OK:',len(r.stdout),'bytes')"
```

在网页上完成一次真实流程：注册邮件验证码到达、管理员/销售/客户登录、企业审核、询价、报价、接受报价、生成并预览合同 PDF、附件上传下载和合同确认。核对中文字体、业务数据及跨企业权限；确认未登录请求不能下载私有附件。SMTP 配置检查不会发送邮件，实际收信必须单独验收。

## 7. 日常操作与故障定位

命令均在 `/opt/oecn/repo/oecn-system` 执行：

```bash
sudo docker compose ps
sudo docker compose logs --tail=100 app caddy
sudo tail -n 100 /srv/oecn/data/logs/application.log
sudo docker compose stop
sudo docker compose up -d --wait --wait-timeout 180
```

配置了 `unless-stopped`，运行中的服务可随 Docker/服务器重启恢复；手动停止的服务需再次执行 `up -d`。Docker 的 unhealthy 状态不会自动触发重启，应配合外部 HTTPS 可用性监测。

常见问题：

- `Permission denied`：确认数据、静态资源及备份目录归 UID/GID 10001，私有 JSON 文件为 10001 所有且可读。不要用 `chmod 777`。
- app 启动退出：检查 SMTP 占位值、JSON、密钥及待执行迁移；生产启动器不会自动迁移。
- 静态资源 404：重新执行 `collectstatic`，确认 Caddy 只读挂载 `/srv/oecn/static`。
- HTTPS 失败：检查 DNS 的 A/AAAA、安全组及 TCP 80/443 是否可达；查看 Caddy 日志。
- 502：检查 app 日志、health 与 8878 监听；备份维护期间会短暂出现。
- PDF 失败：执行上一节的 PDF 验证；确认镜像完整构建和宿主机可用内存，不要另外调用本地试运行启动器。

修改私有 JSON、`.env` 或 Caddyfile 后，在完成必要迁移和检查后重新创建容器：

```bash
sudo docker compose up -d --force-recreate --wait --wait-timeout 180
```

## 8. 备份

```bash
cd /opt/oecn/repo/oecn-system
sudo bash deploy/docker/backup.sh
sudo ls -lh /srv/oecn/backups
sudo docker compose ps
```

脚本使用 flock 防止备份重叠；暂停原本运行的 app，再用已有工具验证并备份数据库和登记附件；成功或失败都尝试恢复此前运行状态，原本停止的 app 保持停止。此过程有短暂维护窗口。工具自身的“Trial remains stopped”提示指备份工具，外层脚本负责恢复容器。备份 ZIP 不包括密钥、SMTP 配置和证书，需另外私下保存配置；ZIP 本身包含敏感业务数据与密码摘要，应保存在有访问限制的存储。

安排每天服务器时间 03:00 备份，执行 `sudo crontab -e` 并添加：

```cron
0 3 * * * /usr/bin/bash /opt/oecn/repo/oecn-system/deploy/docker/backup.sh >> /srv/oecn/backup.log 2>&1
```

若服务器未安装 cron，先执行 `sudo apt-get install -y cron`、`sudo systemctl enable --now cron`。首次手动备份并完成一次恢复演练后再依赖定时任务。定期将 ZIP 和私有配置复制到另一处受限存储，按保留策略清理历史备份并监控磁盘。

## 9. 恢复或迁入已有数据

如果备份来自另一台电脑，通过 WinSCP/SCP 上传到 SSH 用户的受限目录，再复制到 `/srv/oecn/backups`；例如：

```bash
sudo install -m 600 ~/oecn-business-backup.zip /srv/oecn/backups/import.zip
```

恢复前停写，并恢复到新目录。以下例子使用 `import.zip`，日常恢复换成实际备份文件名：

```bash
cd /opt/oecn/repo/oecn-system
sudo docker compose stop app
restore_id=$(date -u +%Y%m%dT%H%M%SZ)
sudo docker compose run --rm --no-deps --user 0:0 \
  --volume /srv/oecn:/recovery --entrypoint python app \
  tools/restore.py /recovery/backups/import.zip \
  --destination "/recovery/data-restored-$restore_id"
```

**只有工具报告恢复并校验成功后，才执行下面的切换**；失败时原数据未被替换，可 `sudo docker compose start app` 恢复原服务。全新安装还没有 app 容器时可跳过停止命令。

```bash
sudo chown -R 10001:10001 "/srv/oecn/data-restored-$restore_id"
sudo chmod 700 "/srv/oecn/data-restored-$restore_id"
sudo mv /srv/oecn/data "/srv/oecn/data-before-restore-$restore_id"
sudo mv "/srv/oecn/data-restored-$restore_id" /srv/oecn/data
sudo docker compose run --rm --no-deps app migrate --noinput
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --force-recreate --wait --wait-timeout 180
```

旧目录保留，验收完成后再按数据保留策略处理。恢复会生成新密钥，密码保留，所有用户需重新登录。若正在执行首次安装，切换后返回第 5 节执行剩余命令；管理员已有则不重复创建。

## 10. 更新与回退

更新前安排维护窗口，保存旧镜像和数据，再切换已发布的新标签（保留 `.env` 和 `/srv/oecn`）。下面以未来的 `v1.0.1` 为例，只有该标签已发布后才能执行：

```bash
cd /opt/oecn/repo/oecn-system
sudo bash deploy/docker/backup.sh
sudo docker image tag oecn-system:local oecn-system:before-upgrade
cd /opt/oecn/repo
git fetch --depth 1 origin tag v1.0.1
git switch --detach v1.0.1
cd oecn-system
sudo docker compose build --pull app
sudo docker compose stop app
sudo docker compose run --rm --no-deps app check --deploy --fail-level ERROR
sudo docker compose run --rm --no-deps app migrate --noinput
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --force-recreate --wait --wait-timeout 180
```

停机后的迁移或启动失败时不要继续业务写入；核对错误，必要时恢复旧代码、配置和镜像。未修改数据库结构时可以重新标记旧镜像并创建 app：

```bash
sudo docker image tag oecn-system:before-upgrade oecn-system:local
sudo docker compose up -d --no-build --force-recreate app
```

已迁移数据库结构时，必须评估兼容性；需要完整回退则用第 9 节恢复升级前备份，并同步回退代码/配置。备份后产生的新业务数据不会自动合并回来。

## 验证记录与上线边界

已通过 Compose 解析、10 项生产/备份恢复测试及 Linux 备份脚本的成功、失败、停止状态检查。本地 Docker 引擎无法持续连接，未完成镜像构建和 Caddy 二进制校验；目标服务器须执行第 5 节的构建和 Caddy 校验，以及证书签发、真实 SMTP、重启和完整业务验收。此前全量回归有 16 个已记录的失败用例，在 Django 5.2.17 和 5.2.18 结果一致，未因升级引入；详情见 `docs/reviews/2026-10-09-django-upgrade.md`。容器健康不代表这些业务差异已处理，应先完成小范围验收。

官方参考：[Docker Compose 插件](https://docs.docker.com/compose/install/linux/)、[Linux host 网络](https://docs.docker.com/engine/network/drivers/host/)、[Caddy 自动 HTTPS](https://caddyserver.com/docs/automatic-https)、[Playwright Linux 镜像依赖](https://playwright.dev/python/docs/docker)。

# Ubuntu 内网 Docker 安装教程

目标服务器：`luf@luf-acloud`。代码目录：`/home/luf/apps/oecn-system`。访问地址：`http://172.18.0.195:3030`。

本教程对应 `oecn-ubuntu-lan-20261010.tar.gz`，包内入口为 `INSTALL-UBUNTU.md`。这是需要联网构建的源码安装包，包含 Django 5.2.18、Docker 配置、内网 HTTP 适配和备份工具；构建时下载基础镜像、Python 依赖及 Chromium，不是离线镜像包。无需在 Ubuntu 宿主机另装 Python、Django、Chrome 或数据库。

包基于已发布的 v1.0.0，增加指定 IP/3030 的内网部署适配；原 GitHub 标签没有变动。不要用原标签的域名 HTTPS 配置替换本包中的 Compose、Caddyfile 和配置样例。

以下安装命令全部在目标 Ubuntu 的 SSH 终端执行。每一段成功后再继续；本包适合单机 SQLite 部署，HTTP 地址只用于可信内网，账号和业务数据在网络上传输时没有 HTTPS 加密。

## 1. 上传和解压

把安装包及同名 `.sha256` 文件通过 WinSCP/SCP 上传到 `/home/luf/apps`。在你当前的 `luf@luf-acloud:~/apps$` 终端执行：

```bash
cd /home/luf/apps
sha256sum -c oecn-ubuntu-lan-20261010.tar.gz.sha256
tar --keep-old-files -xzf oecn-ubuntu-lan-20261010.tar.gz
cd /home/luf/apps/oecn-system
ls Dockerfile compose.yaml INSTALL-UBUNTU.md
```

校验应输出 `OK`。包只有一个顶层目录 `oecn-system`。首次安装要求该目录尚不存在；`--keep-old-files` 避免覆盖已有代码。若已有部署，请先按第 10 节安排更新，不要直接覆盖运行目录。

## 2. 检查 Docker、IP 和端口

```bash
cat /etc/os-release
uname -m
ip -4 addr show
sudo docker version
sudo docker info --format '{{.OSType}} {{json .SecurityOptions}}'
sudo docker compose version
sudo systemctl enable --now docker
sudo ss -ltnp '( sport = :3030 or sport = :8878 )'
df -h / /srv
```

`172.18.0.195` 必须已经配置在这台 Ubuntu 的网卡上；本包不会修改服务器网卡。3030 和 8878 应未被其他服务占用。使用系统级 Docker Engine（`linux`，无 `rootless`）和 Compose 插件 2.20+，CPU 为 x86_64 或 aarch64，并预留镜像、附件及备份空间。

已有 Docker，但 `docker compose` 不存在时，先按 [Docker 官方 Ubuntu 安装说明](https://docs.docker.com/engine/install/ubuntu/#install-using-the-repository) 配置官方 apt 仓库，再执行：

```bash
sudo apt-get update
sudo apt-get install -y docker-compose-plugin
sudo docker compose version
```

本配置使用 Linux host 网络：Caddy 仅监听 `172.18.0.195:3030`，应用仅监听 `127.0.0.1:8878`。不需要开放 80、443 或 8878。若 UFW 已启用，保留 SSH 规则并添加：

```bash
sudo ufw status
sudo ufw allow in proto tcp to 172.18.0.195 port 3030
```

按实际可信网段进一步限制防火墙来源；客户端必须能够路由到该内网 IP。不要把这个 HTTP 端口转发到公网。服务器构建需要访问镜像仓库、PyPI、Debian 软件源及 Playwright 下载站，注册邮件需要访问你的 SMTP 服务。

## 3. 创建持久目录和配置邮件模式

首次安装执行：

```bash
cd /home/luf/apps/oecn-system
sudo install -d -m 700 /srv/oecn /srv/oecn/config /srv/oecn/data \
  /srv/oecn/backups /srv/oecn/caddy-data /srv/oecn/caddy-config
sudo install -d -m 755 /srv/oecn/static
sudo chown 10001:10001 /srv/oecn/data /srv/oecn/backups /srv/oecn/static
if sudo test ! -e /srv/oecn/config/production.json; then
  sudo install -o 10001 -g 10001 -m 600 deploy/docker/production.example.json \
    /srv/oecn/config/production.json
fi
sudoedit /srv/oecn/config/production.json
```

样例已经固定以下值，请保持不变：

```json
"OECN_HOST": "172.18.0.195",
"OECN_LAN_ORIGIN": "http://172.18.0.195:3030",
"OECN_VAR_DIR": "/var/lib/oecn",
"OECN_STATIC_ROOT": "/public/static",
"OECN_BROWSER_DIR": "/opt/browsers"
```

上面只是字段片段，编辑完整 JSON 时保留外层大括号及逗号。暂不接入邮件服务时设置 `"OECN_REGISTRATION_EMAIL_MODE": "disabled"`，SMTP 字段可省略或保留原样；此时自助注册同时暂停，已有账号登录、管理员生成并手工分享邀请链接和站内通知继续可用。

已有安装包需要先按 `docs/disable-email.md` 应用关闭邮件更新并重建镜像，旧镜像不支持 `disabled`。启用发信时将模式改为 `smtp`，填写真实的 `OECN_SMTP_HOST`、`OECN_SMTP_PORT`、`OECN_SMTP_USER`、`OECN_SMTP_PASSWORD` 和 `OECN_SMTP_FROM`；此模式下 `REPLACE_ME` 必须替换，否则程序拒绝启动。

587/STARTTLS 通常使用 `OECN_SMTP_TLS="1"`、`OECN_SMTP_SSL="0"`；465/隐式 TLS 使用端口 `"465"`、TLS `"0"`、SSL `"1"`，以邮箱服务商要求为准。JSON 中所有值都保持字符串。邮箱密码只保存在服务器此私有文件中。

本包无需创建 `.env`、配置域名或申请证书。数据目录和容器路径的对应关系如下：

| Ubuntu 路径 | 内容 |
| --- | --- |
| `/home/luf/apps/oecn-system` | 源码、Compose、教程 |
| `/srv/oecn/config/production.json` | IP 和 SMTP 私有配置，只读挂入应用 |
| `/srv/oecn/data` | SQLite、密钥、私有附件、日志及临时文件 |
| `/srv/oecn/static` | collectstatic 生成的公开静态资源，Caddy 只读挂载 |
| `/srv/oecn/backups` | 校验备份 ZIP |
| `/srv/oecn/caddy-data`、`caddy-config` | Caddy 状态 |

代码更新和容器重建不会删除这些持久目录。不要把 `/srv/oecn/data`、`config` 或 `backups` 挂给 Caddy。

## 4. 构建镜像并校验代理

```bash
cd /home/luf/apps/oecn-system
sudo docker compose config --quiet
sudo docker compose build --pull app
sudo docker compose pull caddy
sudo docker compose run --rm --no-deps caddy \
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
```

首次构建包含 Chromium 和中文字体，下载时间取决于服务器网络。构建或 Caddy 校验失败时先解决错误，不要继续初始化或启动。

## 5. 初始化密钥、数据库和管理员

全新空库安装时，仅执行一次密钥创建：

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

已有 `secret.key` 时跳过此命令，它不会覆盖旧密钥。此安装包不含你本机的数据库、附件和账号；要保留原有业务数据，先上传原系统生成的校验备份 ZIP，按第 9 节恢复后再执行下面的命令。

```bash
sudo docker compose run --rm --no-deps app check --deploy --fail-level ERROR
sudo docker compose run --rm --no-deps app migrate --noinput
sudo docker compose run --rm --no-deps app seed_products
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose run --rm --no-deps app createsuperuser
```

`createsuperuser` 交互输入邮箱和至少 8 位的密码，没有默认管理员密码；已有管理员时跳过。`seed_products` 只补缺少的型号，不覆盖现有产品。

HTTP 模式下 Django 会提示 HTTPS 重定向、Secure Cookie 和 HSTS 的安全警告，这是本内网方案的明确限制；实际配置错误仍会阻止启动。对外上线时应切换回域名 HTTPS，不能把这些设置作为公网配置。

## 6. 启动和访问

```bash
sudo docker compose up -d --wait --wait-timeout 180
sudo docker compose ps
sudo docker compose logs --tail=80 app caddy
curl -fsS http://172.18.0.195:3030/health/
curl -I http://172.18.0.195:3030/static/js/workspace.js
curl -I http://172.18.0.195:3030/app/login/
```

预期：app 为 `healthy`，Caddy 为 `running`；health 返回 `status: ok`；静态文件和登录页返回 200，没有跳转到 HTTPS。

在同一内网的电脑浏览器打开：

- 首页：`http://172.18.0.195:3030/`
- 工作台/管理员登录：`http://172.18.0.195:3030/app/`

使用第 5 节创建的管理员账号登录工作台，管理账号、产品和企业。不要使用后端 8878 端口访问。

继续验证 PDF 浏览器依赖：

```bash
sudo docker compose run --rm --no-deps app shell -c \
"import subprocess,sys; r=subprocess.run([sys.executable,'tools/render_contract_pdf.py'],input='<html><body>合同 PDF 测试</body></html>'.encode('utf-8'),capture_output=True,timeout=60,check=True); assert r.stdout.startswith(b'%PDF-'); print('PDF OK:',len(r.stdout),'bytes')"
```

上线验收还需在网页完成：注册邮件收码、管理员/销售/客户登录、企业审核、询报价、定向订单、合同 PDF 预览和生成、附件下载、客户确认。确认中文字体、刷新后的数据保存及跨企业权限。健康检查不会发送 SMTP 邮件，也不代替业务验收。

## 7. 日常操作和排错

```bash
cd /home/luf/apps/oecn-system
sudo docker compose ps
sudo docker compose logs --tail=100 app caddy
sudo tail -n 100 /srv/oecn/data/logs/application.log
sudo docker compose stop
sudo docker compose up -d --wait --wait-timeout 180
```

运行中的服务使用 `unless-stopped`，可随 Docker/服务器重启恢复；手动停止后用 `up -d` 重新启动。`unhealthy` 不会自动触发重启。

| 现象 | 处理 |
| --- | --- |
| `cannot assign requested address` | `ip -4 addr show` 确认本机实际有 172.18.0.195；核对网卡配置 |
| `address already in use` | 检查 3030、8878 占用，处理冲突后再启动 |
| app 退出 | 看日志，检查 SMTP 占位值、JSON、密钥及待执行迁移 |
| `Permission denied` | 数据/静态/备份目录和配置文件由 UID/GID 10001 拥有，不用 chmod 777 |
| 静态文件 404 | 重跑 collectstatic，核对 `/srv/oecn/static` |
| 400/403 或登录后退出 | 只使用指定 IP、端口和 HTTP；核对 HOST、LAN_ORIGIN 及浏览器 Cookie |
| 本机能打开、其他电脑打不开 | 核对客户端路由、防火墙及 TCP 3030 入站规则 |
| 502 | 检查 app 健康及 8878 监听；备份维护期间可能短暂出现 |
| PDF 失败 | 执行第 6 节验证，检查镜像构建、浏览器依赖和内存 |

修改配置文件后重建运行容器，使新配置和挂载生效：

```bash
sudo docker compose up -d --force-recreate --wait --wait-timeout 180
```

## 8. 备份

```bash
cd /home/luf/apps/oecn-system
sudo bash deploy/docker/backup.sh
sudo ls -lh /srv/oecn/backups
```

备份脚本短暂停写，备份完成或失败后恢复应用原来的运行状态；原来停止的应用不会被自动启动。备份包含数据库和登记的私有附件，并带校验清单；不包含 SMTP 配置、旧密钥和日志。私有配置需单独安全备份，ZIP 应复制到另一台机器。

如需每天按服务器时间 03:00 备份，用 `sudo crontab -e` 添加：

```cron
0 3 * * * /usr/bin/bash /home/luf/apps/oecn-system/deploy/docker/backup.sh >> /srv/oecn/backup.log 2>&1
```

## 9. 从备份恢复或迁移原数据

上传原系统的校验 ZIP 到 `/home/luf/oecn-business-backup.zip`。先完成第 3、4 节，首次导入可跳过第 5 节密钥创建；恢复工具会生成新密钥。

```bash
cd /home/luf/apps/oecn-system
sudo install -m 600 /home/luf/oecn-business-backup.zip /srv/oecn/backups/import.zip
# 已有运行容器时停写；首次安装尚无 app 容器时跳过此行。
sudo docker compose stop app
restore_id=$(date -u +%Y%m%dT%H%M%SZ)
sudo docker compose run --rm --no-deps --user 0:0 \
  --volume /srv/oecn:/recovery --entrypoint python app \
  tools/restore.py /recovery/backups/import.zip \
  --destination "/recovery/data-restored-$restore_id"
```

只有出现 `Restored and verified` 才在同一个 SSH 终端继续切换。失败时原数据未变，已有服务可用 `sudo docker compose start app` 恢复。目的目录必须为新目录。

```bash
sudo chown -R 10001:10001 "/srv/oecn/data-restored-$restore_id"
sudo chmod 700 "/srv/oecn/data-restored-$restore_id"
sudo chmod 600 "/srv/oecn/data-restored-$restore_id/secret.key"
sudo mv /srv/oecn/data "/srv/oecn/data-before-restore-$restore_id"
sudo mv "/srv/oecn/data-restored-$restore_id" /srv/oecn/data
sudo docker compose run --rm --no-deps app migrate --noinput
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --force-recreate --wait --wait-timeout 180
```

首次安装回到第 5 节补齐检查、产品初始化和管理员创建；已有管理员不重复创建。旧目录保留，密码保留，所有用户需要重新登录。

## 10. 后续更新

更新时继续使用内网配置，并保留 `/srv/oecn`。安排维护窗口，先备份和保存旧镜像：

```bash
cd /home/luf/apps/oecn-system
sudo bash deploy/docker/backup.sh
sudo docker image tag oecn-system:local oecn-system:before-upgrade
sudo docker compose stop
```

保留旧代码目录，把新包解压到新的空目录后构建。确认新包的 Compose 和 Caddyfile 仍对应该内网地址，再执行迁移、collectstatic 和 `up -d --force-recreate`。不要重新创建密钥或覆盖私有配置。

若未改变数据库结构，可恢复旧代码/代理配置并将旧镜像重新标记为 `oecn-system:local`；已迁移数据库结构时需先评估兼容性，必要时按第 9 节恢复升级前数据。恢复到旧备份会丢失备份之后的业务写入。

## 本包的验证范围

内网 HTTP 登录、CSRF 来源限制、Cookie、拒绝公网 HTTP 配置、原有 HTTPS 默认配置、备份恢复和 JavaScript 已在开发环境验证。完整定向订单浏览器流程验证了缺少 `crypto.randomUUID` 时仍可生成有效 UUID、提交订单并确认合同。

本机 Docker 引擎不可连接，未完成实际 Linux 镜像构建及 Caddy 二进制校验；第 4、6 节须在目标 Ubuntu 执行。真实 SMTP、重启和完整业务验收也须在服务器完成。此前全量回归有历史失败记录，本次未重跑全量；详见包内 `docs/reviews/2026-10-09-django-upgrade.md`，不能仅凭容器健康判定全部业务已验收。

官方参考：[Docker host 网络](https://docs.docker.com/engine/network/drivers/host/)、[Caddy bind](https://caddyserver.com/docs/caddyfile/directives/bind)、[Django CSRF 来源](https://docs.djangoproject.com/en/5.2/ref/settings/#csrf-trusted-origins)、[HTTP 可用的加密随机数接口](https://developer.mozilla.org/en-US/docs/Web/API/Crypto/getRandomValues)。

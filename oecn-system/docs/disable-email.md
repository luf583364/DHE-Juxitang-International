# 暂时关闭邮件：Ubuntu 更新步骤

适用目录：`/home/luf/apps/oecn-system`；访问地址仍为 `http://172.18.0.195:3030`。

设置 `OECN_REGISTRATION_EMAIL_MODE=disabled` 后，应用不再要求 SMTP 配置，不发送注册验证码，自助注册也暂停。已有账号登录、管理员邀请开通账号以及站内业务通知继续可用。不会使用固定验证码绕过邮箱验证。旧安装包及旧镜像需要应用下面的更新才能支持此设置。

## 1. 上传并校验更新包

将 `oecn-disable-email-20261010.tar.gz` 和同名 `.sha256` 文件通过 WinSCP/SCP 上传到 Ubuntu 的 `/home/luf/zip_file`。下面所有命令都在目标 Ubuntu 的 SSH 终端执行，每段成功后再继续。

```bash
cd /home/luf/zip_file
sha256sum -c oecn-disable-email-20261010.tar.gz.sha256
tar -tzf oecn-disable-email-20261010.tar.gz
```

校验必须输出 `OK`。更新包只包含 7 个应用文件及本说明，不包含数据库、密钥、服务器私有配置、Compose 或 Caddyfile。

## 2. 备份代码并应用更新

如果 app 已经运行，先执行 `sudo docker compose stop app` 安排短暂维护；首次安装尚未启动时跳过。备份和解压：

```bash
cd /home/luf/apps/oecn-system
update_id=$(date -u +%Y%m%dT%H%M%SZ)
tar -czf "/home/luf/zip_file/oecn-code-before-mail-$update_id.tar.gz" \
  config/settings.py config/production.py \
  accounts/registration.py accounts/page_views.py \
  templates/accounts/auth.html static/js/register.js static/js/ui.js
sudo cp --preserve=mode,ownership /srv/oecn/config/production.json \
  "/srv/oecn/config/production.before-mail-$update_id.json"
tar -xzf /home/luf/zip_file/oecn-disable-email-20261010.tar.gz \
  -C /home/luf/apps/oecn-system
```

这里需要替换代码，所以不要添加 `--keep-old-files`。本更新不改变数据库结构，不需要恢复或清空数据库，也不要重新生成已有 `secret.key`。

## 3. 关闭邮件配置

```bash
sudoedit /srv/oecn/config/production.json
```

将现有这一项的值改为：

```json
"OECN_REGISTRATION_EMAIL_MODE": "disabled"
```

保持完整 JSON 合法。IP、端口、数据路径等配置保留原值。SMTP 字段可以保留原样，关闭模式会忽略它们，无需填写密码。

## 4. 重建并检查

```bash
cd /home/luf/apps/oecn-system
sudo docker compose build app
sudo docker compose run --rm --no-deps app check --deploy --fail-level ERROR
```

这些命令要求已存在 `/srv/oecn/data/secret.key`。如果首次安装还没创建密钥，先按原安装教程第 5 节的命令创建一次。仅改私有 JSON 并重启旧镜像无法生效，必须完成本次镜像构建。

首次安装尚未初始化数据库时，继续执行原安装教程第 5 节的 `migrate`、`seed_products`、`collectstatic` 和 `createsuperuser`。已有数据库和管理员的安装不必重复初始化账号。

## 5. 收集静态文件并启动

```bash
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --force-recreate --wait --wait-timeout 180
sudo docker compose ps
curl -fsS http://172.18.0.195:3030/health/
```

浏览器打开 `http://172.18.0.195:3030/app/login/`，应显示“自助注册暂时关闭，请联系管理员开通账号。”注册页返回登录页。旧浏览器标签页发起验证码发送或注册时，会返回 `registration_disabled`，不会显示发送成功。

新账号由管理员在工作台生成邀请链接，并通过现有渠道手工交给对应人员；邀请链接中的 token 属于账号凭据，不公开分享。邀请开通和密码重置无需邮件投递。现有登录、合同、订单和站内通知不变。

## 后续恢复邮件

接通 SMTP 后，将模式改回 `smtp`，补齐真实 SMTP 配置，再执行 `sudo docker compose up -d --force-recreate --wait --wait-timeout 180`。对接公司的 HTTP 邮件网关仍需要相应适配，本更新没有实现该接口。

## 本次验证

已验证关闭模式下不会发送验证码或创建挑战/账号，已生成的验证码不能继续用于注册，注册页和登录提示一致，管理员邀请开通及登录仍可用，生产配置可在缺少 SMTP 或保留占位值时通过检查。原 SMTP 与本地试用注册测试保持通过。开发沙箱限制了监听端口的测试，实际 Docker 镜像构建和代理访问需通过上面的 Ubuntu 命令验证。

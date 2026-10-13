# Ubuntu 合并更新包：2026-10-10 r2

本包包含上一份账号页和密码规则补丁，以及同步进行的邮件关闭模式、工作台侧栏和采购概览调整。它直接更新下面列出的应用文件，适用于原 Ubuntu 内网安装包、已安装邮件补丁、已安装账号页补丁或两者都已安装的项目，不需要再逐个应用旧补丁。

- 登录、邀请设置/重置密码、修改密码页使用一致的米白背景、深绿圆角面板和材料图。
- 新密码至少 8 位、最多 128 位，取消姓名/邮箱相似性限制，保留常见密码、纯数字和两次输入一致性检查。
- 支持 `OECN_REGISTRATION_EMAIL_MODE=disabled`：关闭注册邮件与自助注册，保留已有账号登录和管理员邀请；SMTP 模式仍然可用。
- 工作台侧栏使用角色图标并调整文字和间距，企业采购空间不再用企业名称首字母作图标；采购首页标题改为“采购工作概览”。

目标目录：`/home/luf/apps/oecn-system`。访问地址：`http://172.18.0.195:3030`。包内不含数据库、密钥、服务器私有配置、Compose 或 Caddyfile；数据库结构没有变化。文件清单见 `FILES.txt`。

## 1. 上传并校验

把以下两个文件上传至 Ubuntu 的 `/home/luf/zip_file`：

```text
oecn-update-20261010-r2.tar.gz
oecn-update-20261010-r2.tar.gz.sha256
```

下面的命令均在 Ubuntu SSH 终端执行，每段成功后再继续：

```bash
cd /home/luf/zip_file
sha256sum -c oecn-update-20261010-r2.tar.gz.sha256
tar --keep-old-files -xzf /home/luf/zip_file/oecn-update-20261010-r2.tar.gz \
  -C /home/luf/zip_file

update_dir=/home/luf/zip_file/oecn-update-20261010-r2
project_dir=/home/luf/apps/oecn-system
cd "$update_dir"
sha256sum -c SHA256SUMS
test -f "$project_dir/manage.py"
```

两次校验都必须通过。解压后如果同名目录已经存在，不要重复解压，先对现有目录执行内部校验。这个包解压到 `zip_file` 中准备更新，项目本身仍在 `apps/oecn-system`。

## 2. 备份代码、镜像和配置

针对已经构建并运行的安装，在同一个 SSH 终端执行：

```bash
cd "$project_dir"
update_id=$(date -u +%Y%m%dT%H%M%SZ)
code_backup="/home/luf/zip_file/oecn-code-before-r2-$update_id.tar.gz"
image_backup="oecn-system:before-r2-$update_id"
config_backup="/srv/oecn/config/production.before-r2-$update_id.json"

tar -czf "$code_backup" -C "$project_dir" -T "$update_dir/FILES.txt"
sudo docker image tag oecn-system:local "$image_backup"
sudo cp --preserve=mode,ownership /srv/oecn/config/production.json "$config_backup"
printf '代码备份：%s\n镜像备份：%s\n配置备份：%s\n' \
  "$code_backup" "$image_backup" "$config_backup"
```

保留输出的三条备份位置，回退时需要用到。若刚解压原安装包、尚未构建任何镜像，跳过镜像备份这一条；更新代码后，按原安装教程完成首次数据库初始化、静态资源收集和管理员创建。

## 3. 更新代码并构建镜像

```bash
cp -a "$update_dir/payload/." "$project_dir/"
cd "$project_dir"
sha256sum -c "$update_dir/PAYLOAD.sha256"
sudo docker compose build app
```

本包会替换 `FILES.txt` 中列出的完整应用文件；已应用的旧补丁无需再次安装。代码更新不会修改正在运行的旧容器，成功构建后再进入短暂维护。

如果需要保持邮件关闭，确认 `/srv/oecn/config/production.json` 中已有：

```json
"OECN_REGISTRATION_EMAIL_MODE": "disabled"
```

若要从 SMTP 改为关闭模式，执行 `sudoedit /srv/oecn/config/production.json`，仅修改这一项。保留合法 JSON 和已有 IP、端口、数据路径。SMTP 字段可以保留，关闭模式会忽略它们；继续使用 SMTP 时保留现有配置。

## 4. 检查并切换到新容器

```bash
sudo docker compose run --rm --no-deps app check --deploy --fail-level ERROR
sudo docker compose stop app
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --force-recreate --wait --wait-timeout 180 app
sudo docker compose ps
curl -fsS http://172.18.0.195:3030/health/
```

每条命令成功后再继续。HTTPS、Cookie、HSTS 的部署警告沿用原内网 HTTP 方案。本次无需执行迁移或重新创建账号，不要重新生成已有 `secret.key`。维护阶段失败时，先保持应用停止，再排查或按第 6 节回退。

检查运行中的容器是否真正加载新文件：

```bash
sudo docker compose exec -T app python -c 'from pathlib import Path; p=Path("templates/accounts/auth.html").read_text(); assert "auth-designed auth-{{ mode }}" in p and "minlength=\"8\"" in p; print("新版账号模板已加载")'
curl -fsS http://172.18.0.195:3030/app/join/ | \
  sed -n '/<body /p;/password-hint/p'
```

响应应出现 `auth-designed auth-join` 和“至少 8 位”。仍出现“至少 12 位”时，说明请求仍在访问旧应用模板，先核对项目路径、镜像构建和容器重建；不要只重复刷新浏览器。

## 5. 浏览器验收

按 `Ctrl+F5` 强制刷新后打开登录页，并使用管理员新生成的有效邀请链接检查设置密码页。登录后检查修改密码页、工作台侧栏和采购概览。

- 三种账号页采用相同设计，桌面和手机没有横向溢出。
- 新密码提示至少 8 位；与姓名/邮箱相似的密码不再仅因相似被拒绝，过短、常见和纯数字密码仍会被拒绝。
- 关闭邮件模式下，登录页提示自助注册暂时关闭，注册页返回登录页；已有登录和管理员邀请仍可用。
- 企业工作台侧栏显示企业采购空间及对应图标，采购首页显示采购工作概览；中英文切换、企业资料、询价和订单入口保持可用。

邀请链接仍为单次使用。页面显示“邀请无效、已过期或已使用”时，需要管理员重新生成邀请；页面样式更新不会恢复已经失效的令牌。

## 6. 回退

以下命令使用第 2 节的三个备份变量。如果更换了 SSH 终端，先将它们设为实际备份位置，不要直接复制未赋值的命令。

```bash
cd /home/luf/apps/oecn-system
sudo docker compose stop app
tar -xzf "$code_backup" -C /home/luf/apps/oecn-system
sudo cp --preserve=mode,ownership "$config_backup" /srv/oecn/config/production.json
sudo docker image tag "$image_backup" oecn-system:local
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --no-build --force-recreate --wait --wait-timeout 180 app
sudo docker compose ps
curl -fsS http://172.18.0.195:3030/health/
```

回退恢复本次修改前的代码、镜像、配置和静态资源，已有数据库继续使用。

## 本地预览为什么需要重启

`127.0.0.1:8877` 的本地预览使用现有 `tools/start.py` 启动器，运行进程会缓存 Django 模板。源码修改后，先通过记录的实例身份正常停止，再从项目虚拟环境启动：

```powershell
Set-Location E:\TraeWorkStation\e-juxitang-international\oecn-system
.\.venv\Scripts\python.exe tools/start.py stop
.\.venv\Scripts\python.exe tools/start.py start --no-browser
```

本次本地预览已经完成上述重启，并检查实际 8877 响应为新模板、8 位提示和材料图面板。浏览器刷新即可看到；该操作不代表 Ubuntu 服务器已经更新。

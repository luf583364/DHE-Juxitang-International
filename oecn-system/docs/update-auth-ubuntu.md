# Ubuntu 账号页和密码规则更新

本补丁统一登录、邀请设置/重置密码和修改密码的页面风格。密码至少 8 位、最多 128 位，取消姓名/邮箱相似性限制，保留常见密码和纯数字检查。注册、邀请/重置、修改密码使用相同后端规则，中英文提示同步更新。

适用于之前的 Ubuntu 内网安装包及随后调整过邮件开关的版本。补丁只修改六个运行文件中的对应代码段，沿用当前服务器的注册/邮件开关、数据库和私有配置。

## 1. 上传和解压补丁

上传 `oecn-auth-update-20261010.tar.gz` 及同名 `.sha256` 文件到 `/home/luf/zip_file`，在 Ubuntu 终端执行：

```bash
cd /home/luf/zip_file
sha256sum -c oecn-auth-update-20261010.tar.gz.sha256
tar --keep-old-files -xzf /home/luf/zip_file/oecn-auth-update-20261010.tar.gz \
  -C /home/luf/zip_file
```

校验必须输出 OK。本包解压为 `oecn-auth-update-20261010`，其中包含更新 diff 和本教程。

## 2. 预检和备份代码

检查 `patch` 是否存在；如不存在，安装 Ubuntu 原生工具：

```bash
command -v patch
# 仅在上一行找不到 patch 时执行：
sudo apt-get update
sudo apt-get install -y patch
```

然后进入实际项目目录，先做不修改文件的预检：

```bash
cd /home/luf/apps/oecn-system
patch -p1 --batch --forward --fuzz=0 --dry-run \
  -i /home/luf/zip_file/oecn-auth-update-20261010/update.patch
```

六个文件都预检成功后才继续。若出现 FAILED、Reversed 或 previously applied，停止更新，保留输出；可能是已应用补丁或服务器代码与本包不一致。

备份即将修改的代码：

```bash
auth_backup=/home/luf/zip_file/oecn-auth-before-$(date -u +%Y%m%dT%H%M%SZ).tar.gz
tar -czf "$auth_backup" config/settings.py templates/accounts/auth.html \
  static/css/auth-design.css static/js/auth.js static/js/register.js static/js/i18n-extra.js
sudo docker image tag oecn-system:local oecn-system:before-auth-update
```

## 3. 应用补丁并构建

```bash
patch -p1 --batch --forward --fuzz=0 \
  -i /home/luf/zip_file/oecn-auth-update-20261010/update.patch
sudo docker compose build app
```

每条成功后再继续。构建成功后安排短暂维护，更新静态资源并重建应用容器：

```bash
sudo docker compose stop app
sudo docker compose run --rm --no-deps app check --deploy --fail-level ERROR
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --force-recreate --wait --wait-timeout 180 app
sudo docker compose ps
curl -fsS http://172.18.0.195:3030/health/
```

已有数据库和账号继续使用，本次没有数据库结构迁移。HTTP 的 HTTPS/Cookie/HSTS 警告与原内网方案一致。维护阶段失败时先保持停写，按错误排查或回退。

## 4. 验收

浏览器强制刷新后打开 `/app/login/`、有效邀请的 `/app/join/#邀请令牌` 及登录后的 `/app/password/`。邀请令牌只用于自己的真实邀请，保留单次使用规则。

确认三种账号页都有与登录页一致的米白背景、深绿圆角材料图面板和输入框。新密码和确认密码显示至少 8 位，姓名/邮箱相似的密码不会因此被拒绝；过短、常见和纯数字密码仍被拒绝。改密后其他会话需要重新登录。

## 5. 回退

在同一个 SSH 终端中，`auth_backup` 仍指向第 2 节生成的备份。如换了终端，先设为实际备份文件的完整路径。

```bash
cd /home/luf/apps/oecn-system
sudo docker compose stop app
tar -xzf "$auth_backup" -C /home/luf/apps/oecn-system
sudo docker image tag oecn-system:before-auth-update oecn-system:local
sudo docker compose run --rm --no-deps app collectstatic --noinput
sudo docker compose up -d --no-build --force-recreate --wait --wait-timeout 180 app
```

本补丁在独立测试库完成密码入口、会话、注册、JavaScript 及桌面/移动端浏览器验证；补丁预检与应用也在 Linux 的原始安装包和已有邮件调整的代码上验证。服务器镜像构建及实际验收仍由上面的步骤完成。

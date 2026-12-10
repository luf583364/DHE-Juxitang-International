# DHE-Juxitang-International

东华能源聚烯堂国际业务网站与业务工作台。

[在线体验业务工作台](https://luf583364.github.io/oecn-interview-demo/) · 使用示例数据，无需登录。点击「查看完整流程」可预览从企业审核、询价报价到合同确认的各个环节，也可以在右上角切换管理员、销售和客户视角。

本地目录名称：`e-juxitang-international`。网站现有页面品牌仍使用 OECN；这次目录与仓库重命名不改变业务页面文案。

## 项目内容

| 目录 | 内容 |
| --- | --- |
| `oecn-system/` | 正式开发系统：Django 后端、产品网站、账户权限、询价报价、订单合同、文件、业务工作台、Chatwoot 客服 |
| `redesign-prototype/` | 独立静态原型、材料展示及原型验证脚本 |
| `chatwoot-support/` | 独立 Node.js 客服组件演示；主站实际使用 Django API 接入 |
| `docs/` | 项目设计和实施记录 |
| `启动网站.cmd` | Windows 主站启动入口 |

仓库包含源码、页面、产品图片、数据库迁移、依赖锁定文件、测试和文档。真实数据库、账户信息、上传附件、密钥、Chatwoot 本地配置、缓存、截图和历史压缩备份保留在本机，不进入 Git。旧业务系统的 Git 历史保留为本仓库的祖先提交。

## 首次启动

准备 Python 3.12。在仓库根目录打开 PowerShell：

```powershell
cd oecn-system
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe tools/setup_local.py
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_products
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe tools/start.py start --no-browser
```

管理员账号和密码由使用者交互式创建，没有默认密码。已有本机环境与数据库时，直接双击根目录 `启动网站.cmd`，不要重新初始化。

- 网站：<http://127.0.0.1:8877/>
- 工作台：<http://127.0.0.1:8877/app/>
- 停止服务：`oecn-system/停止试运行.cmd`

上述启动方式为本机试运行，监听回环地址。Ubuntu 服务器使用独立生产配置和 Docker，详见 [Ubuntu Docker 部署步骤](oecn-system/docs/deployment-ubuntu-docker.md)；本地操作见 [操作手册](oecn-system/docs/runbook.md)。

## 从 GitHub 标签部署

在已安装 Docker 的 Ubuntu 服务器上安装并登录 GitHub CLI，然后获取固定版本：

```bash
gh repo clone luf583364/DHE-Juxitang-International /opt/oecn/repo -- --branch v1.0.0.1 --single-branch --depth 1
cd /opt/oecn/repo/oecn-system
git describe --tags --exact-match
```

首次目录权限、生产配置、迁移、静态资源、管理员、HTTPS 和备份步骤见 [完整部署手册](oecn-system/docs/deployment-ubuntu-docker.md)。首次部署还需完成目标服务器的镜像构建、SMTP 和业务验收；版本标签用于固定源码，不代表这些服务器验收已完成。

## Chatwoot 客服

主站使用 Chatwoot **API 收件箱**，后端需要能够访问 Chatwoot 服务。支持侧边拖动吸附入口、中英文界面、消息收发和模板问候。

复制 `oecn-system/config/chatwoot.example.json` 到 `oecn-system/var/chatwoot.json`，只填写服务地址和 API Inbox Identifier；不要填写身份验证密钥、Webhook Secret 或个人 API Token。模板问候的双语展示配置另见 `oecn-system/config/chatwoot-greetings.example.json`。

本地配置不会上传。保存后在客服窗口点击“重新连接”。从受限工具环境启动时，须确保运行进程获准访问内网；可直接使用本机启动脚本。详见 [Chatwoot 接入说明](oecn-system/docs/chatwoot.md)。

## 验证

在 `oecn-system` 目录安装开发依赖后运行测试；浏览器测试需要本机 Chrome，且测试前停止网站以释放 8877 端口：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe tools/start.py stop
.\.venv\Scripts\python.exe manage.py test --noinput
```

## 后续版本

`main` 为主分支。已发布标签包括 `0.1.0`、`0.2.0`、`v1.0.0` 和 `v1.0.0.1`。发布新标签时更新 `VERSION` 和 `CHANGELOG.md`。

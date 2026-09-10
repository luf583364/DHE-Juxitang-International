# DHE-Juxitang-International

东华能源聚烯堂国际业务网站与业务工作台。当前版本 **0.1.0**，保存日期 **2026-09-10**，后续通过 Git 分支和版本标签持续迭代。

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

当前为本机试运行系统，监听回环地址。共享部署需另行配置生产服务、HTTPS、数据库及备份。详细步骤见 [操作手册](oecn-system/docs/runbook.md)。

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

`main` 为主分支，`0.1.0` 为本次保存标签。后续改动使用独立分支，验证后合并；发布时更新 `VERSION`、`CHANGELOG.md` 并创建新的标签，保留 `0.1.0` 不变。

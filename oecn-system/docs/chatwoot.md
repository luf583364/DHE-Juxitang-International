# 首页侧边客服（API 收件箱）

首页右侧固定客服入口，点击显示对话框，支持中英文、文字发送、读取回复、历史消息、关闭/Escape、移动端布局。关闭保留当前草稿。消息通过 Django 后端接入 Chatwoot Client API，无需 Website 域名绑定，也不使用之前独立示例中的 Website Token。

## 当前配置

私有配置文件：`var/chatwoot.json`，后端每次请求读取，修改配置后点击“重新连接”即可。

```json
{
  "base_url": "http://172.18.0.195:3000",
  "inbox_identifier": "在 Chatwoot 的 API 收件箱配置中复制",
  "hmac_secret": ""
}
```

服务器 IP 由用户提供；3000 为截图中的端口，仍需确认服务器实际暴露的端口。本次当前电脑连接此地址失败；若该地址为 Docker 内部 IP，需要使用宿主机可访问 IP 及映射端口。不要将管理员 API Access Token 或 Website Token 填进 inbox_identifier。

1. 登录 Chatwoot → 设置 → 收件箱 → 添加收件箱 → **API**。
2. 起名如 `OECN 网站客服`，加入处理消息的客服成员。此接入使用轮询，无需公网 webhook 回调；API 收件箱的回调 URL 可留空。
3. 在 API 收件箱的配置页复制 **Inbox Identifier**，填入本地配置。
4. 如果开启 HMAC 身份校验，将收件箱的 HMAC 密钥填进 `hmac_secret`。后端使用随机访客标识签名，密钥不会发给浏览器。
5. 打开 <http://127.0.0.1:8877/>，点击右侧入口、重新连接，发出测试消息；在 Chatwoot 回复并确认网页收到回复。

`CHATWOOT_BASE_URL`、`CHATWOOT_INBOX_IDENTIFIER`、`CHATWOOT_HMAC_SECRET` 环境变量可覆盖文件配置。服务端启动时环境变量固定，修改环境变量需重启。

没有域名不会阻碍这种 API 接入。后端需要能访问 Chatwoot；前端只请求同源 Django。`localhost` 指运行程序所在电脑，不能代表远程服务器。截图的 onboarding 公司网站字段只是资料，不是 API 域名绑定入口；若它阻止继续初始化，需依据你安装版本的字段校验完成公司资料。

## 本站接口

### 预设问候与中英文

Chatwoot 的自动问候通常是 `message_type: 3`（template）。接口支持公开的普通消息和模板问候，仍过滤内部备注及 activity 消息。

网站右上角 EN／中文控制客服界面及已配置问候的显示语言。`var/chatwoot-greetings.json` 保存问候原文与中英文展示文案，格式为数组：

```json
[{"source":"后台实际发出的问候原文","zh":"中文问候","en":"English greeting"}]
```

只有 Chatwoot 实际返回的公开模板消息、且原文与 source 完全一致时才应用翻译；不会提前伪造问候。后台更换问候后同步更新 source 和译文。访客输入和普通客服回复保留原文，此功能不提供任意消息的机器翻译，也不改变 Chatwoot 中的原始记录。文字配置修改后重新连接即可读取。

### 请求路径

| 接口 | 用途 |
| --- | --- |
| `GET /app/api/support/config/` | 初始化匿名会话，返回 enabled / error / csrfToken |
| `GET /app/api/support/messages/` | 读取本浏览器会话的最近消息；before=消息ID 向前翻页 |
| `POST /app/api/support/messages/` | JSON `{"content":"你好"}`，须带 X-CSRFToken 与会话 Cookie |

首次发送才创建 Chatwoot 联系人和会话；访客和会话标识只保存在 Django 服务端 session 中，浏览器不能指定其他联系人的 ID。CSRF、现有同源 CSP 和 Cookie 范围保留。接口只返回公开访客/客服消息，不返回内部备注、联系人资料或配置凭证。

窗口打开且页面可见时每 4 秒读取回复。发送失败保留草稿，不自动重发；网络超时可能意味着远端已收到，先重新连接确认后再决定重试。每个会话限制两秒一次发送，单条最多 2000 字。此版本仅文字收发，附件显示占位提示；不含通知、上传文件及跨设备历史同步。关闭浏览器会话/退出业务账户后可能重新开始匿名会话。

尚未配置时允许输入草稿，发送按钮禁用；不会创建本地假消息或伪造客服回复。当前本机试运行访问范围不变；正式公网部署仍需域名/HTTPS或其他可访问入口及部署级限流。现有内存限流仅适用于单进程试运行。

## 验证

```powershell
.\.venv\Scripts\python.exe manage.py test tests.test_support --noinput
```

已通过 7 项后端测试、1 项全站 JavaScript 语法检查和 1 项桌面/手机浏览器测试。自动测试使用模拟 Chatwoot 响应，覆盖会话隔离、请求路径格式、CSRF、消息过滤与故障行为；浏览器测试验证首页匿名访客通过同源接口发送文字并读取模拟回复。真实 Chatwoot 收发需完成上述配置后联调。

参考：[Chatwoot Client API](https://developers.chatwoot.com/api-reference/introduction)、[创建联系人](https://developers.chatwoot.com/api-reference/contacts-api/create-a-contact)、[创建会话](https://developers.chatwoot.com/api-reference/conversations-api/create-a-conversation)、[消息列表](https://developers.chatwoot.com/api-reference/messages-api/list-all-messages)。

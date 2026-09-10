# Chatwoot 简易客服接入

独立演示页 + 一个配置接口，使用 Chatwoot 官方 Website SDK 完成访客会话、发消息、接收客服回复。Node.js 22+，无需 npm 安装依赖。当前模式为匿名访客，不自动传递业务系统账户信息。

## 截图中的“网站”填什么

截图是公司资料 onboarding 页面：填写你实际的业务网站地址。此字段不会注册域名、部署网站或绑定 DNS，也不是消息接口地址。后续创建 Website 收件箱时，同样填写展示聊天组件的业务网站 URL。

例如（仅为示例，不能当作已部署地址）：

| 用途 | 示例 |
| --- | --- |
| 客户访问的业务网站 | `https://www.example.com` |
| Chatwoot 服务地址 / baseUrl | `https://chat.example.com` |
| 本机客服演示页 | `http://127.0.0.1:8899` |
| 同一台电脑上的 Chatwoot | `http://localhost:3000` |

如果暂时没有域名，可先本机开发测试。如果你安装的 onboarding 页面不接受本地 URL，需要填写实际网站域名；随意填一个域名并不会使网站可访问。

截图像是远程电脑上的 Chatwoot。`localhost` 永远指当前浏览器所在的电脑：要在其他电脑测试，baseUrl 必须改为那台服务器可访问的 IP/域名，且 Chatwoot 对应端口和服务需允许访问。公网正式使用时，业务网站和 Chatwoot 都应通过 HTTPS 访问。

## 启动与配置

1. 在 Chatwoot 完成公司资料后，进入“设置 → 收件箱 → 添加收件箱 → Website”。填写业务网站地址，添加负责回复的客服人员（包括需要处理会话的管理员）。
2. 在收件箱“配置”中找到安装脚本，复制里面的 `websiteToken` 和 `BASE_URL`。这里用的是 Website Token，不是个人 API Access Token。
3. 在本目录执行：

```powershell
Copy-Item config.example.json config.json
notepad config.json
node server.mjs
```

将 `config.json` 的 `baseUrl`、`websiteToken` 填成真实值，打开 <http://127.0.0.1:8899>。修改配置后重启服务。也可通过 `CHATWOOT_BASE_URL` / `CHATWOOT_WEBSITE_TOKEN` 环境变量覆盖文件设置。

没有配置时演示页仍可访问，并会显示“客服尚未启用”。配置完成后展示官方浮动聊天窗口和可用的“联系客服”按钮。

默认仅监听 `127.0.0.1:8899`。部署时可用 `HOST`、`PORT` 设置监听地址，配置域名 DNS 与 HTTPS 反向代理；填写公司网站字段不会完成这些部署步骤。

## 接口

`GET /api/chatwoot/config` 返回公开的组件配置：

```json
{"enabled":true,"baseUrl":"https://chat.example.com","websiteToken":"网站收件箱的 Token"}
```

这是组件初始化配置接口，消息由官方 SDK 直接传输至 Chatwoot。服务只公开必要的三个字段，不读取或返回管理员 API 密钥；Website Token 本来就用于浏览器端。SDK 以 `chatwoot:ready` 事件确认就绪，加载失败/超时会提示。

## 加入已有网站

将 `public/support.js` 放进现有网站静态目录，后端提供同样的配置接口（或通过同源反向代理将 `/api/chatwoot/config` 转发到本服务）。在页面底部加入：

```html
<button type="button" data-chatwoot-open disabled>正在准备客服入口…</button>
<p id="support-status" role="status" aria-live="polite"></p>
<script src="/你的静态目录/support.js" data-config-url="/api/chatwoot/config" defer></script>
```

可通过 `window.DHESupport.open()` / `.close()` 打开或关闭聊天；未就绪时 `open()` 返回 `false`。同一页只安装一次本组件，不要再重复粘贴 Chatwoot 安装脚本。这里默认使用同源配置接口，不开放跨域读取。

若未来需要识别登录用户，应在现有已认证后端从会话取用户 ID 并生成 Chatwoot HMAC 签名，再调用 SDK setUser；不要在公开接口接受任意用户 ID 并替它签名。

## 验证

```powershell
node --test
```

实际联调：配置真实收件箱后，在演示页发一条测试消息，在 Chatwoot 中回复，确认前端收到回复。未提供可访问的 Chatwoot 实例和真实 Website Token 时，无法验证实际消息收发。

参考：[官方 Website 收件箱配置](https://www.chatwoot.com/hc/user-guide/articles/1677580558-website-live-chat-settings-explained)、[官方 SDK 使用说明](https://www.chatwoot.com/hc/user-guide/articles/1677587234-how-to-send-additional-user-information-to-chatwoot-using-sdk)。

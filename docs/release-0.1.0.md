# 0.1.0 保存记录

保存日期：2026-09-10。此版本为当前开发项目快照，主分支 `main`，标签 `0.1.0`。

## 验证结果

- Django 全量测试执行 235 项，首次结果为 7 个失败断言、1 项跳过；系统检查无问题。
- 其中两处为测试与客服接入后的页面不一致：语言覆盖检查未读取 `support.js` 的双语词典；产品页断言错误地把客服表单当作旧询价表单。已修正这两处测试，针对性复测 4 项全部通过。
- 尚存的 5 个失败断言均来自 `IsolationTests.test_original_demo_is_unchanged`：`redesign-prototype` 中的 `carbon-fiber.js`、`sales.css`、`sales.js`、`share_preview.py`、`外网预览说明.md` 与旧 `demo-baseline.json` 的 SHA-256 不一致。保留当前原型及历史基准，未为消除失败而重写校验值；后续迭代需单独审查这些原型差异。因此本版本不声明全量测试全部通过。
- 本轮未向实际 Chatwoot 会话发送测试消息。

## 保存范围

保留原有业务系统的 3 次 Git 提交，并将完整项目归并到仓库根目录。源码、资源、迁移、测试、依赖清单、文档及非敏感配置示例进入 Git；真实数据库、账户、上传附件、密钥、运行配置、缓存和本地备份继续保存在本机，由 `.gitignore` 排除。

本地目录由 `E:\TraeWorkStation\desktop_pet` 调整为 `E:\TraeWorkStation\e-juxitang-international`。历史文档中的旧绝对路径保留为历史出处。

## 迁移后检查

新目录下 `manage.py check` 通过，网站重新启动成功，首页 HTTP 200，客服入口存在且配置为启用。Windows 进程仍占用原目录本身，因此原目录只留下空目录；全部项目文件及本地数据已迁入新目录。后续请在新目录打开项目。

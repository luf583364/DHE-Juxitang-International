# OECN 独立业务系统 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.
> 当前环境没有上述 `superpowers:` 命名空间；执行时使用可用的 `executing-plans` 技能，缺少的配套技能不假装已调用。不得因此自动创建其他用户任务或启动子代理。

**Goal:** 在保留现有视觉的基础上，交付内部测试数据环境中可真实持久化、按企业与角色隔离、从邀请注册到合同确认与执行的 B2B 材料销售系统。

**Architecture:** 新建独立 `oecn-system` 模块化单体，Django 同源提供页面及 JSON 接口；复用现有页面、样式和材质交互，不引入新的前端框架。关系数据库保存业务、会话和操作记录，私有目录存放上传文件，仅通过鉴权下载接口访问。

**Tech Stack:** Python 3.12；Django 5.2 LTS 的实施时最新安全补丁（安装时核验、锁定确切版本）；SQLite（仅本地小范围试运行）；原生 HTML/CSS/JavaScript；Django TestCase/TransactionTestCase 与 Playwright。暂不需要 Docker、Redis、消息队列、云存储或邮件服务。

---

## 0. 状态与授权边界

- 日期：2026-09-08。Q1—Q13 的业务决策已经用户逐项确认。
- **2026-09-08 用户已要求按本方案开始实施，并指定 ponytail。** 技术方案与补充默认规则进入实施；下文测试仍为计划，实际结果见新系统 docs/progress.md。
- 用户确认后在当前任务分批实施；每批报告改动与验收结果。若希望并行执行，可另行明确授权；默认不新建任务、不自动分派编码代理。
- 当前工作区不是 Git 仓库，没有可直接创建的 worktree。确认后在新项目目录单独初始化本地 Git，阶段提交仅包含新系统源代码；不初始化或上传整个旧工作区，不配置远程推送。
- 不改 `redesign-prototype` 的页面、静态分享服务或外网通道，不影响当前演示外链。新目录不得放进旧分享目录，不通过符号链接暴露新系统。
- 不登录写入原站，不迁移真实客户数据，不将旧密码用于新系统，不读取无关配置秘密。
- 不对外开放业务接口，不发真实邮件，不购买服务。正式客户试用、内网多机访问、公网发布另行确认与安全验收。

## 1. 已确认的需求（Q1—Q13）

| 决策 | 已确认内容 |
| --- | --- |
| Q1 独立性 | 独立试运行，参照原站流程；测试数据验收后再决定接入或替换，不改原系统真实数据 |
| Q2 闭环 | 注册登录、询价、销售报价、客户确认、订单、合同上传与确认；含企业审核、文件权限、操作记录 |
| Q3 受众 | 内部小范围测试；原外链继续演示，业务系统独立且不接收真实客户资料 |
| Q4 角色 | 客户、销售、管理员；客户仅本企业，销售仅所分配客户，管理员分配/审核/产品/账号管理；文件同权限 |
| Q5 企业成员 | 一企多账号，共享企业询价/订单；管理员关联成员，不能凭同名自行加入 |
| Q6 企业认证 | 未认证可询价/收报价，接受报价转订单前必须通过；退回说明原因，可重提；关键注册信息变化重新审核 |
| Q7 报价 | 销售直接发布；币种、计价单位、数量、贸易条件、有效期必填；修改出新版本并保留历史，只接受最新有效未撤回版本；客户可提修改需求 |
| Q8 订单合同 | 接受报价生成待合同确认订单并锁定报价；销售上传合同，客户确认该版本，销售核对后标记执行中；更换合同重新确认；变更不覆盖历史；取消记录原因，执行后客户申请、销售处理 |
| Q9 账号开通 | 邀请注册，由测试人员自行设置密码；管理员关联企业、分配销售；无匿名自由注册 |
| Q10 粒度及商品 | 单询价单型号，无部分接受/拆单/合单；管理员维护商品中英文介绍、单位、技术附件、上下架；初始五型号；无公开售价/实时库存；历史订单保留快照 |
| Q11 通知 | 真实站内通知和未读；邮件只进入私有测试发件箱，不外发 |
| Q12 语言 | 客户完整 EN/中文；销售和管理员一期中文；不自动翻译用户需求或合同 |
| Q13 实施 | 代理提出易维护技术方案，含数据库、私有文件、备份恢复、自动测试；独立本地运行；付费、外发邮件及公开业务系统另确认 |

不包含在线支付、财务核销、真实物流追踪、电子签章、ERP 集成、库存扣减、多币种自动换算、订单拆合或合同自动法律文本生成。系统确认只记录业务操作，不声称有电子签署能力。

## 2. 事实、证据与选型

### 2.1 当前事实

- `E:/TraeWorkStation/desktop_pet/redesign-prototype/app.js` 使用 fixtures/localStorage/会话内文件；`preview.py` 和 `share_preview.py` 都不是业务后端。
- 原站证据为 `audit-screenshots/home.png`、`materials-hub.png`、`rfq.png`、`member-center.png`、`company-info.png`、`express-detail.png`。字段/入口可核实，后端审批与状态机不可由截图推定。
- 参考 `docs/plans/2026-09-08-sales-homepage-decisions.md` 与 `2026-09-08-buyer-workspace-upgrade.md`，其中旧物流概念不纳入一期。
- 本机：Python 3.12.8、SQLite 3.45.3、Node 24.13.0、Git 2.55.0。Docker CLI 已安装但服务停止；未确认 PostgreSQL 可用。本机 Python 小版本并非最新，不将它作为未来公网运行环境的安全基线。

### 2.2 ADR-001：复用前端 + Django 模块化单体（Proposed）

上下文：业务以权限、审批、状态流转和持久化为核心，现有原生前端已经获认可。

决定：同源 Django 页面与接口，使用框架的身份认证、会话、CSRF、表单校验、ORM 和迁移；产品/账号等管理界面可利用受限 Django Admin，销售报价和客户流程提供专门页面。Django Admin 的写操作也必须调用业务规则，不允许绕过状态流转直接改库。

取舍：减少自建认证和部署单元；代价是新增 Python 业务栈，现有原型脚本需拆出 API 层与状态渲染。业务服务保持模块边界，不做通用工作流引擎。

备选：Node 全栈可复用 JavaScript，但需额外组合身份、后台管理与迁移组件；前后端框架全面重写会扩大视觉回归和构建维护成本，本阶段不选。

### 2.3 ADR-002：SQLite 仅用于本机试运行（Proposed）

决定：使用已有 SQLite，文件存于新系统私有数据目录。迁移及访问通过 Django ORM，金额数量以定点整数持久化，业务计算使用 Python Decimal，不依赖 SQLite 浮点运算。

取舍：无需另装数据库服务，易启动；不承诺高并发和高可用。SQLite 写入并发有限，不能依赖 `select_for_update()` 获得行锁。关键写事务使用短事务、明确写锁策略、条件更新、数据库唯一约束及幂等检查，并测试独立连接并发。锁冲突需返回可理解的重试提示，不能产生半笔订单。

备选：PostgreSQL 更适合后续共享环境和并发写入，但当前需新增安装维护。多人部署前评估切换 PostgreSQL，并实际验证迁移、金额、约束及并发测试；不宣称换配置就已迁移成功。

### 2.4 ADR-003：演示与业务环境彻底隔离（Proposed）

决定：旧演示不动。新系统复制允许复用的 HTML/CSS/JS 和当前使用的三张产品图片，保存来源与文件哈希；禁止复制旧截图、备份、浏览器数据、日志、凭据和原型 fixtures 到新系统运行数据。

新系统初始只监听 `127.0.0.1:8877`（实施前检测占用，冲突时明确报错）。不绑定 `0.0.0.0`，不更改 Cloudflare 通道。独立 Cookie 名称与数据目录；浏览器 Cookie 不以端口隔离，因此旧 HTTP 预览与新系统的命名/请求日志也需考虑，不能只靠不同端口判断安全隔离。

结构：

```text
旧演示 + 原临时外链（保持不变）

本机测试浏览器
  └─ 新系统：页面 / 同源业务接口 / 会话和 CSRF
       ├─ accounts：邀请、成员、销售归属、权限
       ├─ trading：企业审核、产品、询价、报价、订单、合同
       ├─ documents：私有上传与受控下载
       └─ events：操作记录、站内通知、测试发件箱
            ├─ SQLite：持久化业务及事件
            └─ 私有文件目录：证照与合同，不作为静态目录
```

## 3. 已随实施授权确认的实现默认规则

以下是 Q13 委托下并随本方案实施授权确定的具体规则，不冒充原站既有规则。

### 3.1 账号、权限与成员变化

- 一名客户账号一期归属一家企业；企业内客户成员均能对本企业询价/报价/合同执行客户操作，记录具体操作者，不增加企业内部审批角色。
- 一个企业一期分配一名销售；未分配的询价由管理员看到并分配。调换销售后旧销售立即失去客户及文件访问权限，新销售可读取业务历史。
- 禁用账号后既有会话也不能继续访问；业务身份/企业/销售字段由服务器决定，不信任请求中的 role/company_id。成员调离后不能继续使用旧文件地址。
- 邀请绑定邮箱、角色、企业，随机一次性令牌，数据库保存摘要，默认有效 72 小时；重发撤销旧令牌；不在访问日志、异常报告和 Git 中记录令牌/密码。首次设置密码并原子消费邀请。
- 修改密码验证原密码，丢失密码走管理员发起的一次性重置邀请；无共享默认密码。初始管理员由本机交互式命令设置，测试账号由工厂/邀请建立。
- 框架密码哈希、密码校验、数据库会话、CSRF、登录节流；失败提示不泄露账号是否存在。HTTP 仅允许回环测试，HTTPS/Secure Cookie 属于部署前强制门槛。

### 3.2 企业与产品

- 企业资料保留原站 13 项字段和六类材料。初次审核必需企业名称、注册全称、国家、注册编号、注册地址、总部地址、电话及两类文件（执照、注册证明）；其余可选。若当地没有对应材料，在本地测试阶段使用明确的测试文件，不伪造真实证件。
- 关键变更字段：企业名称、注册全称、国家、注册编号、注册地址及两类必需证明文件。保存关键变更即撤销当前认证资格，提交后进入待审核；非关键联系方式变更记录日志但不自动撤销认证。
- 审核基于提交时的版本快照；审批过程中又修改资料时，不能批准旧版本覆盖新资料。管理员通过/退回均记录操作者、版本、时间和意见，退回必须有原因。
- 产品初始数据仅五型号及材料类别；不编造性能认证。商品删除使用下架，历史报价和订单中的名称、型号、单位、价格、条件、技术附件版本不被商品编辑改变。
- 暂不允许客户输入未知型号直接生成订单；可提交文字材料需求，由销售与管理员确认型号后再报价，未绑定有效产品不能发布报价。

### 3.3 询价与报价

- 单型号；保留已核实的 RFQ 字段（数量、单位、目标价、预算、币种、需求、贸易条款、运输方式、目的地、交期、付款条款）。草稿真实入库，提交后客户通过修改需求记录沟通，不覆盖报价所依据的已提交需求快照。
- 报价单价最多 4 位小数，数量最多 3 位小数；按单位明确报价，数量与计价单位相同后计算。金额使用 Decimal 按货币精度四舍五入；初始 USD/CNY/EUR 两位小数，不自动转换币种或吨/千克。不假定税率或计算税款；报价注明含税/未税/待确认及费用说明，发布时不能保留影响总额的未决费用。
- 单价和数量必须正数，设合理输入上限防溢出；最终显示金额以服务器计算为准，不信任浏览器总价。
- 有效期发布时必填，按服务器 UTC 比较，界面明确本地时区；新版本发布后旧版本失效，旧报价接受请求返回冲突并引导刷新。
- 最新、有效、未撤回、对应已认证企业、没有生成订单、产品可交易等条件在同一事务内复核。一个询价只能成功生成一个订单，重复提交返回已创建订单，不重复产生日志通知。不同浏览器同时点击也成立。
- 接受成功后不得继续发布该询价新报价；调整转为订单变更沟通，不能悄悄覆盖已接受报价。

### 3.4 订单与合同

```text
接受有效报价 → 待合同确认 → 客户确认当前合同 → 待销售核对 → 执行中
                       ↑          |
                       └─ 更换合同 ┘
执行中 → 申请取消 → 销售同意：已取消 / 驳回：继续执行
```

- 无合同文件不能确认，无当前版本客户确认不能进入执行；服务器再次检查当前合同版本和报价快照。
- 更换合同时保留旧文件及确认记录，新版本需要再次确认。执行中的订单如需换合同，界面明确提示会暂停系统内后续执行操作、重新走客户确认及销售核对，保留此前执行历史；不声称撤回已发生的线下履约。
- 价格/数量等商业变更须在新变更版本中记录差异、原因及双方确认，不允许直接编辑锁定字段。第一阶段如变更功能未完成，应拒绝此类修改并明确提示，不能用直接改订单顶替已承诺能力；交付前补齐变更确认测试。
- 进入执行前，客户或负责销售可取消，原因必填；执行后客户提交取消申请，销售批准或驳回并说明原因，待处理期间不允许重复申请。管理员代办仍遵循同样流程并留记录。
- 一期闭环终点为“执行中”或“已取消”；不增加收款/发货/结算/自动完成状态，不把取消/确认解释为法律效力判定。

### 3.5 私有文件、事件、失败处理

- 文件默认 PDF/JPG/PNG，单个不超过 10 MiB；校验扩展名、实际内容类型、图片解码及大小，拒绝 HTML/SVG/可执行文件，随机内部存储名。受控下载统一鉴权、attachment、nosniff，原始文件名不能作为路径。类型检查不等于病毒扫描，不宣称已提供恶意文件检测。
- 合同、证照、报价关联资料必须有明确企业/业务关联；文件下载权限每次重查。产品技术文件一期也通过受控下载接口，未登录者只浏览产品描述。
- 文件与数据库异常要清理失败的临时文件；已关联历史文件不物理覆盖/自动删除。大文件超限、缺失文件、磁盘满显示明确错误，不先提交成功状态。
- 业务变更、审计事件、通知与测试邮件记录在同一数据库事务内；失败整体回滚，重试不重复通知。此阶段不连接 SMTP，不使用 console 邮件输出泄露邀请令牌。
- 测试发件箱仅管理员可查，明确“未发送”；站内通知仅本人可读，链接打开仍重新做业务权限检查。审计对管理员只读，记录 actor/action/object/version/time/差异摘要，不记录密码、会话令牌或文件全文；不宣称具有防数据库管理员篡改能力。
- 应用重启后保留业务记录和附件。数据库故障不得回退到演示 fixtures，网络错误不得冒充提交成功。

## 4. 目标文件布局

所有下列相对路径均以 `E:/TraeWorkStation/desktop_pet/oecn-system/` 为根；旧项目只读复用。

```text
manage.py, requirements.in, requirements.lock, .gitignore, README.md
config/{settings.py,urls.py,wsgi.py}
accounts/{models.py,services.py,policies.py,forms.py,views.py,urls.py,admin.py,migrations/,tests/}
trading/{models.py,services.py,money.py,forms.py,views.py,urls.py,admin.py,migrations/,tests/}
documents/{models.py,storage.py,views.py,urls.py,migrations/,tests/}
events/{models.py,services.py,views.py,admin.py,migrations/,tests/}
templates/{home.html,accounts/,buyer/,sales/,admin/}
static/{css/,js/,assets/}
tests/{factories.py,test_permissions.py,test_acceptance.py,test_concurrency.py,test_backup.py,e2e/}
tools/{start.py,backup.py,restore.py}
启动试运行.cmd, 停止试运行.cmd
docs/{runbook.md,acceptance.md,asset-provenance.md}
var/{app.sqlite3,private-media/,test-mail/,logs/}  # 不进 Git、不由静态服务暴露
backups/                                      # 不进 Git、不覆盖既有快照
```

模型建议：User、Company、Membership、Invitation、CompanySubmission、Product、ProductDocument、Inquiry、InquiryRevision、QuoteRevision、Order、OrderRevision、ContractRevision、Confirmation、CancellationRequest、StoredDocument、AuditEvent、Notification、TestMail。企业销售归属可直接作为 Company 字段；不建空泛的授权/审批引擎。用户模型必须在首次迁移前确定。

## 5. 实施任务（先测试、再最小实现、再回归）

以下均为确认后执行的计划。通用命令在新项目根目录运行：

```powershell
.\.venv\Scripts\python.exe manage.py test <测试模块> --verbosity 2
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

每项步骤拆成单独操作，每步约 2—5 分钟；一个任务可包含多个这样的测试/实现循环。仅测试真实行为，禁止为了让测试变绿删除权限断言。完成小批次后以显式文件列表本地提交，不使用覆盖用户改动的 Git 命令。

### Task 1：隔离项目、配置和运行基础

Files：创建 `manage.py`、`config/settings.py`、`config/urls.py`、`config/wsgi.py`、`requirements.in`、`requirements.lock`、`.gitignore`、`tests/test_isolation.py`。

1. 先保存旧页面与分享白名单文件哈希，仅作为回归证据；核对新目录不存在、端口未占用。
2. 创建配置测试，断言启动默认回环地址、邮件不外发、私有目录不在静态目录；先运行看到模块缺失失败。
3. 新目录建立隔离虚拟环境，核验 Django 5.2 安全补丁及依赖兼容性后锁定版本；不升级全局 Python、不复用旧项目虚拟环境。独立本地 Git 忽略数据库/文件/秘密/日志/备份。
4. 最小 Django 配置及健康检查，唯一命名会话 Cookie，错误响应无堆栈/秘密；建立应用包及测试包。
5. `manage.py test tests.test_isolation`、`manage.py check` 预期通过；验证没有改动旧项目哈希，提交基础文件。

### Task 2：账号、邀请及密码

Files：`accounts/models.py`、`services.py`、`forms.py`、`views.py`、`urls.py`、`migrations/0001_initial.py`；`accounts/tests/test_invitation.py`、`test_sessions.py`；`templates/accounts/`。

1. 测试邀请邮箱/角色/企业绑定、过期、撤销、重复消费、弱密码、无邀请注册被拒。
2. 运行 `manage.py test accounts.tests.test_invitation`，预期未实现失败。
3. 自定义 User、Invitation、会话认证、邀请接受和重置密码，使用框架哈希与验证；初始管理员交互创建，无预设口令。
4. 添加真实 Client CSRF 测试、失败节流、退出/禁用/改密码旧会话失效测试；修复直到 `accounts.tests` 全过。
5. 迁移检查无遗漏并提交；不把测试临时密码写入运行配置或交付说明。

### Task 3：企业归属、销售分配与权限

Files：`accounts/policies.py`、`accounts/services.py`、`accounts/admin.py`、`tests/factories.py`、`tests/test_permissions.py`。

1. 工厂建立两企业、两销售、同企业两客户、未关联客户和管理员，仅写入测试数据库。
2. 增加跨企业详情/列表/导出/写入测试，以及伪造 company_id/role/assigned_sales 的越权测试，先失败。
3. 实现服务器端作用域查询和动作权限，管理员关联成员及分配销售；企业同名不自动关联。
4. 增加销售更换、成员移除、账号禁用后旧 URL/会话失效测试。
5. `manage.py test tests.test_permissions` 预期全过，阶段提交。

### Task 4：私有文件基础

Files：`documents/models.py`、`storage.py`、`views.py`、`urls.py`、`migrations/0001_initial.py`；`documents/tests/test_storage.py`、`test_access.py`。

1. 测试正确文件上传下载、未登录/跨企业拒绝、扩展名伪装、超限、路径穿越、缺失文件及存储失败。
2. 运行 `manage.py test documents.tests`，先观察未实现失败。
3. 实现私有随机路径、受控下载、事务关联和失败清理；没有通用 `/media/` 静态路由。
4. 补充销售调离后附件链接失效及下载审计测试，确认响应头与原字节正确。
5. 全部通过后提交。此时只交付文件机制，不宣称企业审核/合同已完成。

### Task 5：事件、通知与测试邮件

Files：`events/models.py`、`services.py`、`views.py`、`admin.py`、`migrations/0001_initial.py`；`events/tests/test_events.py`。

1. 测试事件事务回滚时无通知、重复事件不重复未读、其他用户不能读/标记通知、测试邮件仅管理员可见。
2. `manage.py test events.tests` 先失败。
3. 建立审计、站内通知和私有测试发件箱，业务事件通过唯一标识去重；禁止实际 SMTP 调用。
4. 测试中替换 SMTP 构造器为抛错函数，执行所有通知操作仍应通过；检查日志无令牌和密码。
5. 提交并将事件服务接入后续业务事务。

### Task 6：产品与企业审核

Files：`trading/models.py`、`forms.py`、`services.py`、`admin.py`、`migrations/`；`trading/tests/test_products.py`、`test_verification.py`；`templates/buyer/company.html`。

1. 测试产品上下架、非管理员不能修改、五型号种子幂等、不含虚构规格。
2. 测试企业资料草稿、必需材料、提交快照、带原因退回、重提及关键字段变更撤销认证。
3. 先分别运行两测试模块看到失败，再实现每个最小服务。
4. 增加“审批旧版本时资料已变更”冲突及销售不能自行审核企业测试。
5. 全过后提交，页面提供清晰版本与状态，不将资料完整视为审核通过。

### Task 7：真实询价与草稿

Files：`trading/models.py`、`forms.py`、`services.py`、`views.py`、`urls.py`；`trading/tests/test_inquiries.py`；`static/js/api.js`、`static/js/buyer.js`；`templates/buyer/inquiries.html`。

1. 测试一个型号、正数量、贸易字段、服务端验证、持久化草稿及未认证仍可提交。
2. 运行 `manage.py test trading.tests.test_inquiries`，先失败。
3. 实现草稿保存/提交/修改需求记录；提交者、企业和销售由服务端决定，提交后写通知和事件。
4. 测试换浏览器同企业可见、其他企业不可见、API 错误不展示成功、无产品绑定不能进入正式报价。
5. 全过后提交；移除新系统运行页面中的 fixtures，localStorage 仅允许语言等非业务偏好。

### Task 8：报价版本与金额

Files：`trading/money.py`、`models.py`、`services.py`、`views.py`；`trading/tests/test_money.py`、`test_quotes.py`；`templates/sales/quotes.html`、`templates/buyer/quotes.html`。

1. 测试单价/数量定点精度、金额舍入、单位不一致拒绝、非法币种/超限值拒绝、不信任客户端总价。
2. 测试草稿/发布/撤回、过期与新版本生效、旧版本只读、客户修改需求、非负责销售不能报价。
3. 各测试先失败后逐项实现；有效期由服务端时钟统一判断，日期显示时区。
4. `manage.py test trading.tests.test_money trading.tests.test_quotes` 全过；检查价格不泄露给其他企业或无关销售。
5. 阶段提交，不预设自动税费、汇率和运费规则。

### Task 9：接受报价、快照与并发幂等

Files：`trading/services.py`、`models.py`、`migrations/`；`tests/test_acceptance.py`、`tests/test_concurrency.py`。

1. 编写以下完整行为测试；`accepted_quote_case()` 在 `tests/factories.py` 创建已认证企业、同企业客户、有效产品及最新已发布报价：

```python
from django.test import TestCase
from tests.factories import accepted_quote_case
from trading.models import Order
from trading.services import accept_quote


class AcceptanceTests(TestCase):
    def test_repeated_acceptance_returns_one_order(self):
        case = accepted_quote_case()
        first = accept_quote(actor=case.customer, quote_id=case.quote.pk)
        second = accept_quote(actor=case.customer, quote_id=case.quote.pk)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Order.objects.filter(inquiry=case.inquiry).count(), 1)
```

2. `manage.py test tests.test_acceptance` 先失败；实现事务内重新校验、快照、条件更新与唯一约束。
3. 分别加入未认证/认证已撤销、旧版本、过期、撤回、跨企业和报价撤回竞争的失败测试。
4. `TransactionTestCase` 使用文件测试数据库和两个独立连接并发接受；断言最多一订单、一组成功事件，冲突重试仍返回原订单。不得仅用串行双点击或内存数据库代替此测试。
5. `manage.py test tests.test_acceptance tests.test_concurrency` 全过再提交；记录 SQLite 锁冲突行为，禁止用增加超时冒充并发安全。

### Task 10：合同、订单变更与取消

Files：`trading/models.py`、`services.py`、`views.py`、`migrations/`；`trading/tests/test_contracts.py`、`test_order_changes.py`、`test_cancellation.py`；`templates/buyer/orders.html`、`templates/sales/orders.html`。

1. 测试没合同不可确认、确认旧版本失败、没当前确认不可执行；先失败后实现上传版本/客户确认/销售核对。
2. 测试换合同后必须重确认、重复点击不重复记录、旧合同可按权限查询而不覆盖。
3. 测试价格/数量变更生成新版本与差异，旧订单快照不可写，新变更必须对应新合同并重新确认；不同版本竞争返回冲突。
4. 测试执行前取消及原因、执行后申请/批准/驳回、重复申请和越权拒绝。
5. 三个模块全过后提交，界面明确系统确认非电子签名，不出现虚假的付款/发运状态。

### Task 11：前端移植、销售与管理员入口

Files：`templates/home.html`、`templates/buyer/`、`templates/sales/`、`templates/accounts/`；`static/css/{sales.css,workspace.css,system.css}`；`static/js/{sales.js,buyer.js,sales-workspace.js,api.js,pellet-renderer.js,pellet-pile.js,carbon-fiber.js}`；`static/assets/`；`docs/asset-provenance.md`。

1. 先复制允许的已认可视觉资产并记录来源/哈希，不复制旧分享脚本和备份。沿用中性浅灰采购工作台、黑金销售首页。
2. Playwright 先写客户页面持久化、销售收询价/发报价、管理员审核/分配的失败验收，再逐页面接同源接口。
3. 补齐加载/空/错误/无权限/登录过期状态；真实成功只能来自接口结果，不在新系统保留演示提交分支。
4. 首页登录后保留所选产品到询价；未邀请用户只能浏览，不能通过旧抽屉匿名提交真实询价。
5. `tests/e2e/test_buyer_flow.py` 与 `test_sales_admin_flow.py` 全过后提交；受限 Django Admin 不替代销售业务页面，不暴露超级用户自由改状态入口。

### Task 12：客户端完整双语与交互回归

Files：`static/js/i18n.js`、`locale/`、`templates/`；`tests/e2e/test_languages.py`、`test_responsive.py`、`test_materials.py`。

1. 为邀请/登录/审核/报价/订单/文件/通知/错误提示逐页建立 EN/中文断言，先证明缺项失败。
2. 翻译系统文字与枚举；保留客户原文、合同文件及管理员意见原语言；API 错误使用稳定错误码并由界面本地化。
3. 回归 360、390、768、1440、1920px；键盘弹窗焦点、空列表、表单错误、弱网重复点击和减少动画偏好。
4. 移植 PP/CF 回归到新系统地址，验证首页不回退到早期图像、不出现缺失资产或 JS 错误。
5. 上述模块全过后提交，同时旧演示首页哈希保持不变。

### Task 13：启动、备份恢复与操作手册

Files：`tools/start.py`、`backup.py`、`restore.py`、`启动试运行.cmd`、`停止试运行.cmd`；`tests/test_backup.py`、`test_launcher.py`；`docs/runbook.md`。

1. 先写测试：错误运行路径不能暴露目录、占用端口不能接管未知服务、重复启动不产生重复实例、停止只命中新系统进程。
2. 实现启动前配置/迁移检查、回环绑定、独立进程识别；不要每次启动自动覆盖配置、重建数据库或导入示例业务。
3. 备份前停止业务写入，使用 SQLite backup API 保存一致数据库，加上私有附件清单与校验和；失败不宣布备份成功，秘密配置不写进普通共享压缩包。
4. 还原默认到新的隔离目录，校验完整性与附件哈希；不覆盖运行目录，不以递归删除清空任何项目目录。
5. `manage.py test tests.test_backup tests.test_launcher` 全过；实际还原到临时隔离环境，验证订单数量、当前合同、文件可下载、权限仍生效后提交。

### Task 14：综合验收与交付

Files：`tests/e2e/test_full_journey.py`、`tests/test_security_boundary.py`、`docs/acceptance.md`、`README.md`。

1. 从空测试数据库迁移、建立管理员、邀请客户和销售，完整走注册→企业资料→询价→审核→报价→接受→订单→合同→客户确认→销售执行。
2. 用另一企业客户、无关销售和匿名会话尝试每个敏感详情/写入/下载；全部拒绝且不泄露业务字段。
3. 全部 Django 测试、迁移检查、Playwright 全流程、断网/重启持久化、并发接受及备份恢复测试通过；测试 SMTP 严格禁用。
4. 只作本机小范围性能冒烟，记录机器与数据量、五并发会话下读写耗时、冲突率及错误；不据此承诺正式容量/SLA。
5. 校验旧演示文件哈希、原站无访问写入、现有通道无配置变更。输出已通过/未通过/不在范围内清单，附启动说明和仍需正式部署前处理的项目。
6. 阶段提交并交付；不得把缺少权限/合同版本/备份还原验证的版本标为已完成，更不能因页面可打开就宣称生产就绪。

## 6. 分批检查点

| 批次 | 任务 | 可验收结果 |
| --- | --- | --- |
| A 基础 | 1—3 | 独立启动、邀请登录、企业/销售权限可通过接口验证 |
| B 资料 | 4—7 | 私有文件、通知审计、产品、企业审核、真实询价 |
| C 交易 | 8—10 | 报价版本→唯一订单→合同与变更确认→执行/取消 |
| D 页面 | 11—12 | 客户/销售/管理员实际可操作，客户 EN/中文与原视觉回归 |
| E 交付 | 13—14 | 一键启动、备份恢复、跨角色与端到端验收 |

每批报告实际完成情况、测试命令和结果；涉及范围变化先确认。未完成的批次明确标注，不用“后台已做好”泛指只有页面完成。

## 7. 非功能边界与上线前门槛

- 不承诺本机高可用。关机/休眠会停止试运行；备份默认手动执行及升级前执行，无定时外发、无自动清除旧备份。恢复能力需实测，不能把同机备份称为异地灾备。
- 初始默认回环本机；将来多机或公网访问须确认运行主机/域名/HTTPS、最新安全运行时、生产 WSGI/ASGI 服务器、数据库迁移、受控文件与恶意文件检测策略、日志/监控、备份恢复和邮件配置。不能直接把 Django 开发服务器挂到原临时通道。
- 所有安全测试用于已授权的本地测试环境；不针对原站尝试漏洞利用。
- 本计划不提供法律或合规结论。正式使用前，业务方确认报价条款、合同模板、资料收集范围与留存要求；系统不替他们编造法律有效性。

## 8. 官方技术依据

- Django 5.2 LTS 与 Python 3.12 支持：https://docs.djangoproject.com/en/5.2/releases/5.2/
- SQLite 的并发、定点数及事务限制：https://docs.djangoproject.com/en/5.2/ref/databases/#sqlite-notes
- 部署、安全配置、私有文件及 HTTPS 检查：https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

以上用于技术选型；实施时再核验补丁及依赖版本并锁定，不把文档版本或本机版本冒充最新安全版本。

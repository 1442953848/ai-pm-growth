# 完整产品验收记录

验收日期：2026-11-30

## 需求对照

| 用户要求 | 实现 | 可复核证据 |
|---|---|---|
| 教材和实例逻辑全盘重构 | 改为“目标岗位 → 能力诊断 → 计划 → 今日任务 → 证据 → 项目 → 求职反馈”产品闭环 | `AI产品成长产品蓝图/README.md`、`curriculum.json`、产品首页与成长路径 |
| 不再像 Demo | 有账号、服务端会话、SQLite 持久化、任务门槛、项目门槛、作品集、内容库 | `main.py`、`db.py`、`auth.py`、`test_app.py` |
| 实时位置加入模型判断 | 任务证据、项目成熟度、JD 提取和今日教练均调用模型判断 | `ai_service.py`、`llm.py`、`/api/tasks/{week}/review`、`/api/jobs`、`/api/projects/{id}/review`、`/api/ai/coach` |
| 支持迭代而不是一次硬判定 | 每次评审保存 `ai_runs`；结构错误自动修复一次；重新评审可读取上一次缺口 | `ai_runs` 表、`/api/ai/history`、`rework` 流程 |
| 无法调用模型时不冒充 AI | 错误码、provider、model、mode 全部保存并返回；界面显示规则降级 | `AIService` fallback、AI 状态接口 |
| 用户在界面配置模型 | 支持 Moonshot、OpenAI-compatible、本地 Ollama；用户密钥服务端加密，前后端均不回显明文 | `/api/model-settings`、`secrets_store.py`、模型设置页 |
| 学习引导足够可执行 | 每个任务提供分步动作、预计时间、具体产出、证据模板、示例、反思问题、快速自测和任务教练 | `/api/tasks/{week}/guide`、`/api/tasks/{week}/tutor`、任务工作台 |
| 信息优先而不是只给题目 | 打开任务即自动生成信息包：从 33 项站内资料中选 5 个高相关内容块，提供关键结论、摘录、完整实例、验收规则和相关行业情报 | `/api/tasks/{week}/briefing`、`learning_brief.py`、`test_task_briefing_provides_structured_information` |
| 自动获取行业变化 | 服务启动或用户打开页面时检查缓存，每 6 小时后台同步固定官方 RSS/Atom；来源失败保留旧缓存并显示状态 | `/api/intel`、`/api/intel/refresh`、`intel.py`、`test_rss_item_is_cleaned_classified_and_normalized` |
| 控制信息过载 | 行业情报先按当前周能力相关性排序，只展开本周最相关 5 条，其余折叠；24 周内容按明确任务章节映射 | 行业情报页、`PREFERRED_RESOURCES_BY_WEEK` |
| 草稿与进度可持续 | 证据、复盘、步骤进度和投入时间自动保存，关闭后可续学 | `/api/tasks/{week}/draft`、`test_task_draft_can_be_resumed` |
| 使用过程中随时可问 | 所有页面提供“问教练”，读取当前页面、当前任务、能力和最近错误，并保存对话 | `/api/mentor/ask`、`/api/mentor/history`、全局帮助按钮 |
| 当前先保证线下稳定 | 服务只监听 `127.0.0.1`；公网隧道已关闭；PM2 守护与登录自启已验证 | PM2 status、本机健康检查、启动项 |
| 完整教材与实例进入产品 | 内容中心动态读取教材、实例册和 Labs README，不再要求离开产品 | `/api/content`、`/api/resource` |
| 真实持久化 | 用户、会话、目标、任务、技能、项目、JD、活动记录写入 SQLite | `data/product.db` |
| 用户权限隔离 | 所有用户资源按 `user_id` 过滤；服务端会话；会话级 CSRF | API 测试与代码检查 |
| 新手诊断 | Onboarding 使用 10 个与真实工作结果相关的场景题，按八维归并，允许“不知道 / 没做过”，并明确不是能力认证 | `/api/diagnostic`、Onboarding 入门诊断 |
| 不再只“能加不能删” | 项目、岗位、任务草稿、教练对话、个人模型配置、作品集公开链接和账号均有明确编辑或删除路径 | `test_job_can_be_edited_and_reanalyzed`、`test_task_artifacts_and_conversations_can_be_cleared`、`test_project_review_expires_after_content_change_and_project_can_be_deleted`、浏览器烟测 |
| 岗位可迭代 | 可修改标题、公司、URL、JD，并重新执行岗位分析；旧分析保留在审计历史 | `PUT /api/jobs/{job_id}`、岗位“编辑并重新分析” |
| 成长路径可进入 | 当前任务可进入；已通过任务可查看只读证据；锁定任务不可打开 | 成长路径页、`openTask()` 只读门禁、浏览器烟测 |
| 学习产物可重置 | 可清空当前草稿、步骤、门槛和本轮评审；可清空任务教练与全局教练历史 | `/api/tasks/{week}/draft`、`/api/tasks/{week}/tutor`、`/api/mentor/history` |
| 账号数据可带走 | 可导出目标、能力、任务、项目、岗位、对话、活动与 AI 评审记录，不导出密码哈希和 API Key | `/api/account/export`、`test_account_data_can_be_exported_and_account_deleted` |
| 账号可彻底注销 | 密码 + “删除我的账号”确认后级联删除用户数据并清空会话 | `DELETE /api/account`、账号设置危险区域 |
| 学习门槛 | 先完成任务才能解锁下一周；必须提交证据、复盘并确认全部门槛 | `test_task_requires_all_gates_and_unlocks_next` |
| 项目完整性 | 进入作品集必须补齐问题、PRD、代码、Demo、评测、复盘和项目门槛 | `ProjectUpdate` 校验与 API 测试 |
| 证据可信边界 | 规则降级必须发现有效链接或产物文件；关键词堆砌不能通过；界面明确标记“结构检查不等于真实性认证” | `test_keyword_only_evidence_cannot_pass_rule_review` |
| 外部网址导入 | 仅公开 HTTP/HTTPS；限制 1MB、超时；阻断私网和保留地址；验证重定向 | `web_import.py`，公网导入 HTTPBin 返回 `public_url` |
| 公开作品集 | 明确生成 token 后才可公开，未公开返回 404 | `test_public_portfolio_requires_explicit_share` |
| 逐项公开 | 任务和项目默认私有；只有用户逐项允许后才进入公开作品集；内容变更自动取消公开 | `/api/portfolio/visibility`、作品集页 |
| 投递转化 | 支持投递状态、简历版本、下一步、复盘和状态统计，覆盖第 21-24 周转化环节 | `/api/applications`、求职雷达投递工作台 |
| 开发主线可运行 | 7 个 Labs 均含代码、示例数据、可复现命令与测试 | `python scripts/test_labs.py` |
| 跨设备界面 | 1440px 桌面与 390px 手机 UI smoke | `screenshots/dashboard.png`、`screenshots/mobile.png` |
| 跨账号越权防护 | 第二账号读取、修改、删除第一账号岗位/项目时返回 404，草稿不会串号 | `test_user_resources_are_isolated_between_accounts` |

## 全量对象矩阵

| 对象 | 新增 | 读取 | 编辑 | 删除/撤销 | 结论 |
|---|---|---|---|---|---|
| 账号 | 注册 | `/api/me`、数据导出 | 显示名、目标、密码 | 永久注销，级联删除 | 完整 |
| 目标与能力 | Onboarding | 能力雷达、目标 | 目标设置；能力随任务通过更新 | 随账号删除 | 完整 |
| 任务 | 系统版本化 24 周 | 当前与历史 | 草稿、步骤、投入时间、评审 | 重置当前任务 | 完整 |
| 教练记录 | 提问 | 任务/全局历史 | 继续追问 | 清空任务或全局历史 | 完整 |
| 项目 | 模板创建 | 项目列表 | 名称、问题、链接、门槛、复盘 | 删除 | 完整 |
| 项目评审 | 执行 AI/规则评审 | 评审结论 | 内容变化自动失效并要求重评 | 随项目/账号删除 | 完整 |
| 岗位 | 手动粘贴/公开 URL | 列表、结构化详情 | 编辑并重新分析 | 删除 | 完整 |
| 作品集 | 生成公开链接 | 私有与公开视图 | 轮换 token | 撤销公开 | 完整 |
| 模型配置 | 用户保存 | 状态与掩码 | 替换配置、恢复默认 | 删除个人配置 | 完整 |
| 内容资源 | 随版本发布 | 站内阅读 | 只读 | 不开放删除 | 版本化输入 |
| AI 运行日志 | 系统自动记录 | 内容中心、用户导出 | 不允许改写 | 随账号删除 | 审计日志 |

## 自动化验证

```text
Python API 与服务测试：35/35 通过
七个 Labs：所有示例与测试通过
浏览器端完整闭环：注册 → 八维诊断 → 路径进入任务 → 信息包 → 教练 → 草稿清空/保存 → 任务评审 → 历史只读 → 逐项公开/公开链接撤销 → 内容阅读 → 行业情报自动分类与刷新 → 项目 CRUD/评审 → 岗位 CRUD/重分析 → 投递看板 CRUD → 模型设置 → 账号导出/注销 → 手机视图
本机健康检查：200
PM2 重启：应用自动恢复
公网隧道：已关闭，待线下验收后再接入固定域名
模型结构化路径：测试通过
模型输出非法后自动修复：测试通过
当前 Moonshot 凭证额度失败时：明确降级为 rules
用户模型配置测试：密钥只保存密文，GET 只返回掩码
任务引导测试：返回步骤、证据模板、示例与反思问题
跨账号隔离：读取、修改、删除均被阻断
浏览器控制台：无脚本异常和意外 API 4xx/5xx
行业来源实测：6/6 个官方 RSS/Atom 连接成功，写入 48 条去重情报
静态分析：Ruff 通过；Bandit Medium/High 为 0
依赖审计：pip-audit 无已知漏洞
```

浏览器审计截图位于 `docs/screenshots/`。内部自动化测试输出不进入发布仓库。

## 当前访问方式

- 本机：`http://127.0.0.1:8787`
- 固定公网入口：按 `deploy/README.md` 配置 Cloudflare Named Tunnel 或 Tailscale

## 已知边界

- 当前没有公网入口；线下验收完成后再接入 Cloudflare Named Tunnel 或 Tailscale。
- 当前数据库为 SQLite 单实例，适合个人和小范围验证，不是高并发生产集群。
- 内容中心为只读，管理员在线编辑尚未实现。
- 模型评审仍取决于用户配置服务的质量、额度与网络；失败时明确降级为透明规则。
- 任务完成证据仍由用户提交，系统尚未接入第三方文件真实性认证或人工导师背书。
- 邮箱目前用于账号标识，未接邮件验证和找回密码。
- AI 运行日志作为审计记录不开放单独篡改；用户可整体导出或注销删除账号数据。

这些边界不影响产品主闭环和跨设备访问，但不把当前版本描述为高并发 SaaS 成品。

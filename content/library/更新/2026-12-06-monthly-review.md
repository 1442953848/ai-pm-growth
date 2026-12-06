# 教材月度复核：2026-12

> 复核日期：2026-12-06
> 上次内容版本：2.0
> 本次内容版本：2.1
> 来源扫描：25/31 可访问

## 本期结论

本月有 5 项可以验证的变化值得记录：

1. 评测不能只有静态测试，需要同时考虑生产行为和对抗审计。
2. AI 生成代码需要独立安全扫描、差异审查和人工复核。
3. 平均分不能抵消关键指标的单项回归。
4. AI 内容治理已成为明确的监管执行重点。
5. 官方人员能力评价流程为认证体系设计提供了现实案例，但不为本产品背书。

成都招聘搜索页可以打开，但返回的是动态应用外壳，没有可核验的岗位正文。因此本期不更新岗位类型、薪资或能力频次，只记录来源可访问性。

## 实质变化与决定

### 1. 三层评测证据

- 来源：OpenAI，《How we measure alignment》
- 原始链接：<https://openai.com/index/how-we-measure-alignment>
- 发布日期：2026-12-03
- 事实级别：模型厂商公开方法论，不是独立监管标准
- 内容：
  - 静态评测用于已知失败、模型比较和回归。
  - 生产监控用于真实任务、工具和长会话。
  - 对抗审计用于发现静态用例未覆盖的失败。
- 影响章节：第 12 章、作品评估蓝本。
- 决定：**Adopt** 作为产品评测原则。
- 限制：厂商文章不能证明所有模型或所有业务都适用；仍须结合自身评测集和真实日志。

### 2. AI 生成代码的独立安全门

- 来源：GitHub，《How do you build securely when AI is writing more of the code?》
- 原始链接：<https://github.blog/security/application-security/how-do-you-build-securely-when-ai-is-writing-more-of-the-code/>
- 发布日期：2026-12-02
- 事实级别：平台厂商工程文章
- 内容：
  - Agent 声称完成、普通测试通过，不等于安全。
  - 需要静态安全分析、依赖和秘密检查、PR 差异审查。
  - AI 扫描是补充，不应替代人工高风险复核。
- 影响章节：第 12 章发布清单、第 13 章项目发布流程。
- 决定：**Adopt** 为工程发布规则。
- 本项目实验：Ruff、Bandit Medium/High、pip-audit、35 项产品测试；结果为通过，但不构成生产安全证明。

### 3. 平均分之外的逐项门槛

- 来源：BAIR，《Delete the Paper, Beat the Authors: Introducing FrontierCS 2》
- 原始链接：<https://bair.berkeley.edu/blog/2026/12/02/fcs2/>
- 发布日期：2026-12-02
- 事实级别：公开研究、代码和隐藏工作负载说明
- 内容：
  - 综合得分更高仍可能因某个指标或隐藏工作负载未达标而失败。
  - 高平均分不能替代逐项硬门槛。
- 影响章节：第 12 章、作品评估蓝本。
- 决定：**Adopt** “总分 + 硬门槛”原则。
- 限制：FrontierCS 2 是研究型 Agent 基准，不直接作为 AI 产品经理课程考核。

### 4. AI 内容治理执法信号

- 来源：中央网信办，《深入开展“清朗·整治 AI 应用乱象”专项行动第二阶段工作》
- 原始链接：<https://www.cac.gov.cn/2026-09/02/c_1790099041364574.htm>
- 发布日期：2026-09-02
- 事实级别：政府监管机构公开通报
- 内容：治理重点包括 AI 虚假信息、换脸换声仿冒、低俗暴力、未成年人伤害、AI 网络水军和违规应用。
- 影响章节：第 12 章。
- 决定：**Adopt** 为内容安全与上线检查项。
- 限制：通报中的个案事实不在本教材中重新裁定；具体产品仍需结合适用法律和专业评审。

### 5. 个人信息保护合规审计人员能力评价

- 来源：中央网信办转发中国网络空间安全协会通知
- 原始链接：<https://www.cac.gov.cn/2026-11/25/c_1797277551485213.htm>
- 发布日期：2026-11-25
- 事实级别：政府网站公开通知
- 内容：包含资格条件、材料审核、统一笔试、高级面试和证书发放。
- 影响文件：认证体系对标。
- 决定：**Assess**，作为真实人员能力评价结构案例。
- 限制：这是个人信息保护合规审计领域，不是 AI 产品经理认证，也不能为本项目背书。

### 6. Gemini API 会话中更新系统指令和工具

- 来源：Google，《Introducing mid-conversation instructions in the Gemini API》
- 原始链接：<https://blog.google/innovation-and-ai/technology/developers-tools/gemini-api-mid-conversation-updates/>
- 发布日期：2026-12-03
- 事实级别：厂商 preview 功能
- 内容：
  - 可在会话中追加系统指令、添加或移除函数工具。
  - 需要后端继续授权每次工具调用。
- 影响章节：第 15 章技术雷达。
- 决定：**Trial**。
- 未做实验原因：需要 Gemini 特定 API 凭证和模型访问；本期不把单厂商 preview 写成跨模型通用原则。

## Source Scan

| 结果 | 来源 |
|---|---|
| 可访问 | A2A、CS2023、网信办生成式 AI 办法、网信办 AI 内容治理、个人信息保护合规审计能力评价、DigComp、法规库、NIST、OWASP LLM/Agent、AWS AI Practitioner、BAIR、FastAPI、GitHub AI Security、GitHub PVR、Google ADK、Gemini 会话中指令、Microsoft AI Fundamentals、OpenAI Alignment、Python、Ragas |
| 仅页面可访问、内容不可自动核验 | 51job、猎聘、BOSS 直聘：返回动态外壳，未提取到岗位正文 |
| HTTP 412 | 成都市人社局 |
| HTTP 403 | ISO/IEC 17024 |
| 超时/连接失败 | MCP 规范页、SFIA、Google Cloud Generative AI Leader、UNESCO AI 能力框架 |

完整响应记录：`source-check-2026-12-06.json`。

## 无法验证

- 成都本月真实岗位数量、薪资变化和能力词频：招聘平台动态页面未返回可核验正文。
- ISO/IEC 17024 被 403 拦截；SFIA 与 UNESCO 本次超时或连接中断。继续使用既有概念，不推断版本变化。
- MCP 最新规范：本次连接超时；不更新 MCP 细节。
- Gemini 会话中指令的跨模型可用性：未做真实实验。

## 实验记录

### TECH-2026-12-01：发布安全门

- 问题：当前产品是否具备可重复的最低安全检查。
- 现状基线：主产品测试、Labs、Ruff、Bandit、pip-audit。
- 唯一主要变化：把三项检查写入 CI 和发布门槛。
- 结果：35/35 产品测试、44/44 Labs 测试、Ruff 通过、Bandit Medium/High 为 0、pip-audit 无已知漏洞。
- 不代表：生产监控、真实用户行为或对抗审计已经覆盖。
- 后续：为真实部署增加错误率、高风险转人工率和成本监控。

## 修改文件

- `content/library/01-成都岗位地图与转型路线.md`
- `content/library/12-AI安全隐私与评测上线.md`
- `content/library/15-技术雷达与持续更新.md`
- `content/source_registry.json`
- `content/assessment_rubric.json`
- `VERSION.json`
- `content/curriculum.json`

## 已打开并验证

- OpenAI alignment article：200，标题、日期和三层结构已核对。
- Google Gemini article：200，标题、日期和 preview 状态已核对。
- GitHub AI code security article：200，正文安全流程已核对。
- GitHub private vulnerability article：200。
- BAIR FrontierCS 2：200，隐藏工作负载和逐项门槛说明已核对。
- 中央网信办 AI 内容治理通报：200，治理重点已核对。
- 个人信息保护合规审计人员能力评价通知：200，评价流程已核对。

## 后续待办

1. 增加生产错误率、人审比例和成本的真实监控后再更新第 12 章案例。
2. 若用户配置 Gemini 测试环境，再做会话中指令的单供应商对照实验。
3. 下月继续手工核验成都岗位正文，不根据 HTTP 200 推断岗位变化。
4. 复核 MCP、ISO/IEC 17024 和 SFIA 的可访问性。

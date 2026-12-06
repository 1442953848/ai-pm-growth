# AI 产品成长舱

**信息优先、证据驱动、可本地自托管的 AI 产品经理转型工作台。**

> **认证状态：非认证自学方案。** 本项目不授予证书、学分、学位或职业资格，不代表任何院校、教育主管部门、厂商或行业协会的背书，也不保证录用或薪资。公开岗位、官方文档、OWASP/NIST 资料和可运行项目只能提供可追溯依据，不能等同于机构认证。

![非认证声明](docs/screenshots/credential-policy.png)

产品进一步按人员认证体系拆出能力标准、作品证据、独立人工考核与受认可认证四层，并公开当前缺口。

![认证体系对标](docs/screenshots/credential-framework.png)

![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Status: Public preview](https://img.shields.io/badge/status-public%20preview-f1c75b)

它解决的不是“学完一门课后做什么”，而是转型过程中更常见的卡点：

> 不知道该搜什么、该读哪一段、哪些信息可信、怎样把知识变成有证据的项目。

系统先完成检索、筛选、组织和解释，再要求学习者做判断、实践、测试与复盘。不会用 AI 代写或伪造作品证据。

![今日任务与信息入口](docs/screenshots/dashboard.png)

## 产品逻辑

```text
目标岗位与八维诊断
→ 24 周能力路径
→ 当前任务信息包
→ 分步指导、实例与模板
→ 学习教练
→ 证据评审与返工
→ 项目作品与公开作品集
→ 行业情报回流下一轮学习
```

## 为什么不是普通课程站

- **信息先行**：打开任务先给结论、教材摘录、实例、验收规则和相关行业变化，不先甩一个空白提交框。
- **自动研究**：固定官方来源每 6 小时检查一次，自动清洗、去重、分类和关联能力。
- **个性化上下文**：任务教练读取目标、当前任务、能力分数、草稿、最近错误和相关情报。
- **可验证作品**：每个任务都有证据门槛；项目必须通过评审才能进入作品集。
- **附件证据**：任务提交必须附带实际 Markdown、文本、JSON、CSV、Python、HTML 或 SQL 文件；服务端保存 SHA-256 指纹。
- **真实持久化**：账号、任务、草稿、项目、岗位、评审与对话写入 SQLite。
- **模型可替换**：支持 Moonshot、OpenAI-compatible 和本地 Ollama；模型失败明确降级。
- **数据可带走**：支持导出个人数据、撤销公开链接和永久注销账号。

![任务信息包](docs/screenshots/task-briefing.png)

求职阶段不是重新退回文本框：岗位分析可以进入投递看板，记录简历版本、下一步与面试复盘。

![投递转化工作台](docs/screenshots/job-pipeline.png)

任务评审要求上传实际产物文件；系统保存指纹，并把附件内容作为不可信证据交给评审流程。

![可核验证据附件](docs/screenshots/evidence-artifact.png)

## 快速开始

### Docker Compose

```bash
# 在 GitHub 仓库页使用 Code → Clone 获取仓库后，进入项目根目录
docker compose up --build -d
```

打开 `http://127.0.0.1:8787`。

### 本地 Python

要求 Python 3.11+。

本项目从源码运行，不宣称提供独立的 PyPI 安装包；课程内容、静态页面和部署文件都属于仓库运行环境的一部分。

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.lock
python -m uvicorn main:app --host 127.0.0.1 --port 8787
```

首次进入时创建本地账号并完成目标设置。数据库默认写入 `data/product.db`，不会提交到 Git。

Windows 用户还可以运行：

```powershell
.\start_local.ps1
```

## 模型配置

模型不是核心信息供给的单点依赖。没有模型时，课程信息包、任务门槛、项目和作品集仍可运行，界面会明确标记规则降级。

登录后打开“模型设置”，可配置：

- Moonshot
- OpenAI-compatible API
- 本地 Ollama

用户 API Key 使用 Fernet 加密保存，接口只返回末四位掩码。部署级默认模型可通过环境变量设置，示例见 [`.env.example`](.env.example)。

## 自动行业情报

系统从固定官方域名同步 RSS / Atom：

- OpenAI News
- Google AI
- Hugging Face
- GitHub AI & ML
- Model Context Protocol
- Berkeley AI Research

情报按八维能力分类，并根据用户当前周任务重新排序。来源状态、原文链接、失败原因和最后成功时间都可查看。不会绕过登录、验证码或招聘平台访问控制。

![行业情报](docs/screenshots/industry-intelligence.png)

## 安全设计

- 服务端会话与登录限流。
- 所有写操作要求会话级 CSRF。
- 用户资源按 `user_id` 隔离。
- PBKDF2-SHA256 密码哈希。
- 模型 API Key 服务端加密，不返回明文。
- 用户提交的岗位 URL 阻断本机、内网和保留地址。
- 公共服务只展示用户主动公开且通过评审的证据。
- AI 结论不能绕过门槛、权限或证据校验。

安全问题报告方式见 [SECURITY.md](SECURITY.md)。

作品集默认全部私有。只有用户逐项选择并显式生成公开链接后才可访问；项目内容变化会自动取消旧公开状态。

![逐项公开的作品集](docs/screenshots/portfolio.png)

## 测试

```bash
python -m unittest -v
python scripts/test_labs.py
python scripts/check_links.py
node --check static/app.js
python -m ruff check .
python -m pip_audit -r requirements.lock
python -m bandit -q -r main.py ai_service.py auth.py db.py intel.py learning_brief.py llm.py secrets_store.py web_import.py -ll
```

完整浏览器闭环：

```bash
python -m pip install -r requirements-dev.txt
playwright install chromium
python scripts/ui_smoke.py
```

浏览器回归默认跳过外部行业源实时刷新，避免第三方网络波动让产品测试随机失败；需要验证实时来源时显式设置 `$env:SKIP_LIVE_INTEL="0"`。

当前基线：`35` 项服务与接口测试、`44` 项 Lab 测试全部通过，浏览器覆盖桌面和移动端。

## 项目结构

```text
main.py              FastAPI 路由、权限和产品流程
ai_service.py        模型结构化输出、评测与规则降级
learning_brief.py    信息优先任务包生成
intel.py             官方来源同步与行业情报缓存
db.py                SQLite schema 与幂等迁移
data/                本地数据库与证据附件（默认不进入 Git）
static/              单页应用与公开作品集
content/             24 周课程、实例、项目模板和来源
content/library/教材在线版.html  可离线打开的非认证教材
scripts/ui_smoke.py  浏览器端完整回归
deploy/              Windows、备份与公网访问说明
docs/                架构、产品设计、自托管与路线图
```

进一步阅读：

- [架构与信任边界](docs/architecture.md)
- [产品设计原则](docs/product-design.md)
- [学习路径依据与非认证声明](docs/curriculum-provenance.md)
- [认证体系对标](docs/credential-benchmark.md)
- [模型配置与降级](docs/model-setup.md)
- [自托管指南](docs/self-hosting.md)
- [功能验收与已知边界](docs/validation.md)
- [独立评审与修复记录](docs/independent-review.md)
- [路线图](docs/roadmap.md)
- [发布流程](docs/release-process.md)

## 当前边界

- 不是经院校、政府或行业协会认证的课程，不授予证书或学分。
- 这是公开预览版，不是高并发多租户 SaaS。
- SQLite 适合个人或小范围可信部署。
- 招聘平台通常需要登录或动态加载；系统不会自动绕过访问控制。
- 邮箱目前只作登录标识，尚未接入邮件验证和找回密码。
- AI 评审依赖所配置模型的可用性；失败时不会伪装成模型结论。

## 贡献

欢迎提交 issue、测试、课程修订和可复现的产品改进。开始前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## License

[MIT](LICENSE)

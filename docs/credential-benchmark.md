# 认证体系对标

> 本文件用于设计参考。所列机构、标准和厂商没有授权、认证、认可或背书本项目，其认证也不能与本文产品或 24 周路径互换。

![认证体系对标界面](screenshots/credential-framework.png)

## 公开基准

| 基准 | 公开结构 | 本项目借鉴点 | 不宣称 |
|---|---|---|---|
| [SFIA](https://sfia-online.org/en) | 数字、数据和技术能力的国际技能与等级框架 | 能力描述、职责等级、可观察行为 | 不宣称通过 SFIA 认证 |
| [DigComp](https://joint-research-centre.ec.europa.eu/digcomp_en) | 欧盟数字能力框架 | 数字能力域与熟练度表达 | 不宣称课程与 DigComp 等效 |
| [UNESCO AI Competency Framework for Students](https://www.unesco.org/en/articles/ai-competency-framework-students) | 学生 AI 能力框架 | AI 素养、伦理、批判判断与人机协作 | 不宣称 UNESCO 背书 |
| [ACM/IEEE-CS/AAAI CS2023](https://csed.acm.org/) | 计算机科学课程知识域 | 软件工程、AI、数据与项目课程的结构化覆盖 | 不宣称等同于计算机学位 |
| [ISO/IEC 17024](https://www.iso.org/standard/52993.html) | 人员认证机构通用要求 | 评价独立性、公平性、记录、复核、申诉与证书治理 | 不宣称符合 ISO/IEC 17024 或已获认可 |
| [AWS Certified AI Practitioner](https://aws.amazon.com/certification/certified-ai-practitioner/) | 厂商 AI 基础认证 | 明确考试范围、准备路径和能力验证 | 不宣称替代 AWS 证书 |
| [Microsoft Azure AI Fundamentals](https://learn.microsoft.com/en-us/credentials/certifications/azure-ai-fundamentals/) | 厂商 AI 基础认证 | 公开考试目标与技能域 | 不宣称替代 Microsoft 证书 |
| [Google Cloud Generative AI Leader](https://cloud.google.com/learn/certification/generative-ai-leader) | 厂商生成式 AI 领导力认证 | 生成式 AI 业务价值、风险和治理结构 | 不宣称替代 Google Cloud 证书 |
| [个人信息保护合规审计人员能力评价](https://www.cac.gov.cn/2026-11/25/c_1797277551485213.htm) | 中央网信办指导、中国网络空间安全协会组织的资格审核、统一笔试、高级面试和证书流程 | 资格条件、材料审核、统一考试、职业道德和证书治理 | 领域是个人信息保护审计，不是 AI 产品经理认证，也不能迁移为本项目背书 |

## 产品采用的四层结构

| 层级 | 当前状态 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| 自学记录 | 已有 | 用户完成过阅读、练习、草稿和反思 | 能力达到岗位要求 |
| 作品证据 | 已有 | 存在文件、测试、项目和评审记录 | 文件真实性或独立能力 |
| 独立人工考核 | 未实现 | 未来可由隔离考官、量规和双评提供 | 当前无此结果 |
| 受认可人员认证 | 未实现 | 未来需具名认证机构和正式协议 | 当前无任何认证合作 |

## 产品逻辑调整

1. **能力标准**：八维能力、任务行为、项目证据和作品集分开建模。
2. **考核蓝本**：每个维度有证据要求、权重和最低分规则，避免只按总平均分通过。
3. **评价证据分层**：自述、附件结构检查、模型评审、人工核验分别标记。
4. **岗位对齐**：成都公开 JD 只作为市场样本，必须记录采集日期和局限。
5. **认证治理**：申诉、复认证、证书编号、公开目录、撤销和利益冲突目前明确列为未实现。
6. **厂商认证**：作为外部学习信号，不与产品自建经历混为一谈。

## 成为正式认证项目还缺什么

- 与具名人员认证机构或教育机构建立合作；
- 证明评价方式覆盖目标岗位能力，而不是只覆盖课程内容；
- 建立评分员培训、评分一致性、双评和争议处理；
- 验证考试环境、身份、题库安全与重复使用风险；
- 定义合格线、复认证周期和失效条件；
- 建立公开证书目录、撤销机制与隐私规则；
- 由独立第三方审查运营是否符合相应标准；
- 在获得正式授权前，继续使用“非认证”表达。

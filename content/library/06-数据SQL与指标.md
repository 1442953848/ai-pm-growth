# 第 6 章　数据、SQL 与指标

> 学习时间：12-16 小时
> 前置要求：第 5 章
> 本章产出：岗位市场数据库、10 条有效 SQL、指标字典、一页数据洞察

## 1. 产品经理为什么必须懂数据

AI 产品会不断产生：

- 输入。
- 模型输出。
- 用户修改。
- 人工审批。
- 工具调用。
- 错误与重试。
- Token、延迟和成本。

如果不懂数据，你只能问“效果好吗”，无法回答：

- 哪类问题失败？
- 错误发生在检索、模型、工具还是人审？
- 高风险错误有没有被漏掉？
- 自动化的收益是否被人工复核成本抵消？
- 版本更新后是否变差？

## 2. 从一张表开始

岗位数据：

| job_id | company | title | city | salary_low | salary_high | experience_years | source | captured_at |
|---|---|---|---:|---:|---:|---:|---|---|
| J001 | A 公司 | AI 产品经理 | 成都 | 18000 | 25000 | 3 | Liepin | 2026-11-28 |
| J002 | B 公司 | 数据产品经理 | 成都 | 15000 | 22000 | 4 | 51job | 2026-11-28 |

### 行列

- 一行代表一个业务对象，例如一份岗位。
- 一列代表一个属性，例如薪资。
- 表必须有主键。岗位表主键可以是 `job_id`。

### 粒度

“一行代表什么”叫粒度。常见错误：

- 一个岗位有多个技能，把技能拼在同一个单元格里，后面难以统计。
- 多次采集同一岗位，却不区分快照。
- 把明细和汇总放在一张表，重复计算。

更好的设计：

```text
jobs        一行 = 一次岗位快照
job_skills  一行 = 某个岗位的某个技能
sources     一行 = 一个招聘来源
```

## 3. SQL 的最小集合

本章使用 SQLite。创建数据库后，以下语句可直接在 DB Browser for SQLite 或 Python `sqlite3` 中运行。

### 3.1 建表

```sql
CREATE TABLE jobs (
    job_id TEXT PRIMARY KEY,
    company TEXT NOT NULL,
    title TEXT NOT NULL,
    city TEXT NOT NULL,
    salary_low INTEGER,
    salary_high INTEGER,
    experience_years REAL,
    source TEXT NOT NULL,
    captured_at TEXT NOT NULL
);

CREATE TABLE job_skills (
    job_id TEXT NOT NULL,
    skill TEXT NOT NULL,
    required_level INTEGER NOT NULL,
    PRIMARY KEY (job_id, skill),
    FOREIGN KEY (job_id) REFERENCES jobs(job_id)
);
```

### 3.2 插入

```sql
INSERT INTO jobs VALUES
('J001', 'A公司', 'AI产品经理', '成都', 18000, 25000, 3, 'Liepin', '2026-11-28'),
('J002', 'B公司', '数据产品经理', '成都', 15000, 22000, 4, '51job', '2026-11-28'),
('J003', 'C公司', 'Agent产品经理', '成都', 20000, 30000, 3, 'BOSS', '2026-11-28');

INSERT INTO job_skills VALUES
('J001', 'PRD', 1),
('J001', 'RAG', 1),
('J001', 'SQL', 0),
('J002', 'SQL', 1),
('J002', 'BI', 1),
('J003', 'Agent', 1),
('J003', '工具调用', 1);
```

### 3.3 查询

筛选：

```sql
SELECT title, company, salary_low, salary_high
FROM jobs
WHERE city = '成都'
  AND salary_low >= 18000
ORDER BY salary_low DESC;
```

去重：

```sql
SELECT DISTINCT company
FROM jobs;
```

聚合：

```sql
SELECT
    COUNT(*) AS job_count,
    AVG((salary_low + salary_high) / 2.0) AS avg_mid_salary,
    MIN(salary_low) AS min_salary,
    MAX(salary_high) AS max_salary
FROM jobs
WHERE city = '成都';
```

分组：

```sql
SELECT
    source,
    COUNT(*) AS job_count,
    ROUND(AVG((salary_low + salary_high) / 2.0), 0) AS avg_mid_salary
FROM jobs
GROUP BY source
ORDER BY job_count DESC;
```

### 3.4 JOIN

统计每项技能出现在多少岗位：

```sql
SELECT
    s.skill,
    COUNT(*) AS job_count
FROM job_skills AS s
JOIN jobs AS j ON j.job_id = s.job_id
GROUP BY s.skill
ORDER BY job_count DESC, s.skill;
```

`JOIN` 的关键是：

- 连接条件是什么？
- 一对多还是多对多？
- 是否会重复主表行？
- 空匹配是否要保留？

### 3.5 CTE

先算岗位中位薪资，再筛高薪岗位：

```sql
WITH job_mid AS (
    SELECT
        job_id,
        title,
        (salary_low + salary_high) / 2.0 AS mid_salary
    FROM jobs
)
SELECT *
FROM job_mid
WHERE mid_salary >= 20000;
```

### 3.6 窗口函数

按来源给岗位排名：

```sql
SELECT
    company,
    title,
    source,
    (salary_low + salary_high) / 2.0 AS mid_salary,
    ROW_NUMBER() OVER (
        PARTITION BY source
        ORDER BY (salary_low + salary_high) / 2.0 DESC
    ) AS salary_rank
FROM jobs;
```

产品经理需要理解：

- `PARTITION BY` 分组。
- `ORDER BY` 在组内排序。
- `ROW_NUMBER` 编号。
- `RANK` 与 `DENSE_RANK` 在并列时不同。

## 4. 指标字典

指标不能只写名字。必须定义：

| 字段 | 含义 |
|---|---|
| 指标名称 | 自动化处理率 |
| 业务问题 | 多少任务无需人工介入完成 |
| 分子 | 系统自动完成且未被人工退回的任务数 |
| 分母 | 进入系统的有效任务总数 |
| 时间窗口 | 按创建日期统计自然日 |
| 过滤条件 | 排除测试、重复和无效输入 |
| 数据源 | task 表和 audit 表 |
| 负责人 | 产品经理与数据负责人 |
| 已知缺陷 | 人工在 24 小时后才退回时可能跨窗口 |

### 指标不是口号

“提升效率”不是指标。可以拆成：

- 单任务平均处理时长。
- 人工修改次数。
- 转人工率。
- 自动处理率。
- 7 日返工率。
- 单任务成本。
- 用户采纳率。

## 5. AI 产品指标树

```text
业务结果
├── 用户价值：处理时长、完成率、采纳率、客户满意度
├── 质量：任务成功、事实正确、引用正确、高风险误放行
├── 效率：自动化率、人工负担、P95 延迟
├── 成本：模型、检索、工具、人工
└── 风险：越权、泄露、失败重试、投诉、审计缺失
```

示例付款审批 Agent：

- 北极星候选：合规前提下节省的人工审核分钟数。
- 安全门槛：高风险误放行率必须为 0。
- 质量：决策符合预期率。
- 效率：自动处理率、P95 处理时间。
- 成本：每单模型成本。
- 运维：工具失败率、转人工原因分布。

## 6. 漏斗、分层与对比

### 漏斗

```text
上传文档 → 解析成功 → 检索命中 → 生成答案 → 用户采纳
```

每个环节的流失原因不同。若只算最终成功率，你不知道应该修解析、检索还是生成。

### 分层

按文档类型、岗位类型、输入长度、风险等级分组。整体准确率 85% 可能掩盖某一类高风险样本只有 40%。

### 同比与环比

- 环比：与上一个相邻周期比较。
- 同比：与去年同期比较。

招聘岗位受季节性影响时，两者含义不同。

### 辛普森悖论直觉

总体 A 方案更好，但按样本类型拆开后，每一类 B 都更好，可能是样本组成不同造成。产品实验必须检查分层和样本分配。

## 7. 实验与因果

A/B 测试的基本条件：

- 明确唯一主要变化。
- 随机或近似随机分配。
- 样本量足够。
- 指标预先定义。
- 实验期间尽量不混入重大其他变化。
- 检查新奇效应、季节性和样本偏差。

AI 产品常见困难：

- 模型输出不完全可复现。
- 用户会修改输出，影响后续结果。
- 高风险场景不能直接在线随机。
- 引入人工审核后，最终指标混合了模型与人的贡献。

不能做高风险随机实验时，使用：

- 离线测试集。
- 小流量灰度。
- 影子模式：系统只建议，不影响真实决策。
- 人工复核和前后对比。

## 8. 数据质量

检查：

- 完整性：关键字段是否缺失。
- 唯一性：是否有重复快照。
- 有效性：薪资是否负数，Token 是否异常。
- 一致性：口径、时区和枚举是否统一。
- 时效性：知识库和实时数据是否过期。
- 可追溯性：每条记录能否找到来源和版本。

### 数据泄露到评测

如果用训练、调参或写 Prompt 时看过的样本做最终测试，结果会虚高。应保留未见过的测试集。

## 9. 项目：岗位洞察与匹配助手

### 数据范围

至少 30 份公开 JD，建议 50 份，覆盖：

- AI 产品。
- Agent 产品。
- 数据产品。
- 企业数字化。
- AI 解决方案。

手工保存公开文本，记录来源和日期。不要对招聘平台做绕过访问控制的自动抓取。

### 分析维度

- 岗位数量。
- 经验要求。
- 薪资区间，注意月薪、年薪、13/14/15 薪、面议。
- 最高频技能。
- 不同岗位类型的能力差异。
- 你已有证据与缺口。

### 输出

1. 数据字典。
2. 10 条可运行 SQL。
3. 一张图表。
4. 一页洞察，不超过五个结论。
5. 一个匹配报告。

### 结论示例

不要写：

> AI 产品经理很火。

改写：

> 在本轮 50 份样本中，企业 AI 与 Agent 岗更频繁要求流程抽象、PRD、工具调用和评测；纯数据产品岗更集中于 SQL、指标和 BI。样本只来自公开页面，去重口径为“公司 + 岗位名 + 职责摘要”，不能代表整个成都市场。

## 10. 本章作业

### SQL 必做题

1. 统计不同来源岗位数。
2. 统计不同岗位类型平均薪资。
3. 找出要求 Agent 且薪资中位值高于 22000 的岗位。
4. 统计每个岗位的技能数量。
5. 找出同时要求 SQL 和 RAG 的岗位。
6. 按经验要求分组统计岗位数。
7. 找出最高薪前 10 个岗位。
8. 计算每个来源出现频次最高的三个技能。
9. 找出没有薪资下限的岗位比例。
10. 对比 AI 产品与数据产品的技能差异。

### 反例题

1. 为什么平均薪资可能误导？
2. 为什么不同平台重复岗位会重复计数？
3. 为什么“模型准确率”不能替代业务指标？
4. 为什么总体成功率上升也可能某些高风险群组变差？

验收：

- SQL 可重复运行。
- 指标有分子、分母和时间窗口。
- 结论有样本范围和局限。
- 不把公开招聘样本包装成全市场权威报告。

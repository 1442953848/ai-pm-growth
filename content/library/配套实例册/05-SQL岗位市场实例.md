# 实例 5　SQL 岗位市场分析

> 目标：从 CSV/JSON 数据开始，建立岗位、技能两张表，跑出真实可解释的结论。
> 时间：2 小时。
> 目录：`labs/sql_market`

## 1. 建数据库

```powershell
cd content\library\labs\sql_market
python init_db.py
python run_queries.py
```

预期看到：

- 20 个模拟岗位。
- 岗位类型分布。
- 技能出现频次。
- 同时要求 RAG 与 SQL 的岗位。
- 每类岗位最高薪样本。

## 2. 用 SQLite 查看单条结果

```powershell
python -c "import sqlite3; c=sqlite3.connect('market.db'); print(c.execute('select count(*) from jobs').fetchone()[0]); c.close()"
```

预期：

```text
20
```

## 3. 自己运行五条查询

打开 `queries.sql`，逐条复制到 DB Browser 或 Python。至少完成：

1. 按岗位类型统计数量。
2. 计算平均展示薪资。
3. 统计每项技能出现次数。
4. 找同时要求两个技能的岗位。
5. 按经验分组的岗位数。

每回答完一条，写：

```text
一行代表：
过滤条件：
聚合方式：
结果解释：
可能误导：
```

## 4. 做一个数据洞察

从查询中得到三条：

1. 哪个技能出现最多？
2. 哪类岗位样本最多？
3. 哪类岗位的薪资区间更宽？

不要写“市场一定需要”，改写：

> 在本轮 20 条模拟样本中，SQL 出现 7 次。样本是教学数据，不能代表成都全市场。

## 5. 修改数据并回归

在 `data/jobs.json` 新建一个岗位，包含技能：

```text
RAG, Prompt, PRD
```

重新初始化数据库：

```powershell
python init_db.py
python run_queries.py
```

观察技能频次和岗位数量变化。

## 6. 测试

```powershell
python -m unittest -v
```

重点理解：

- 主键。
- 外键。
- 为什么外键需要每个连接启用。
- JOIN 为什么可能重复行。

## 7. 自测

1. `jobs` 与 `job_skills` 的关系是一对多还是多对多？
2. 为什么技能不直接塞进 `jobs` 的一个字段？
3. 平均薪资为什么不能直接当个人薪资预期？
4. `COUNT(*)` 与 `COUNT(DISTINCT job_id)` 有什么区别？
5. 如何证明没有因 JOIN 而虚增岗位数？

## 8. 完成标准

- 能自己写 10 条查询。
- 能解释每个指标的分母。
- 能明确“模拟样本”的局限。
- 能新增数据和测试。

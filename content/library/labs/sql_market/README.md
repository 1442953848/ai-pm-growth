# SQL 岗位市场跟做实例

无需安装数据库，使用 Python 自带的 SQLite。

## 初始化和查询

```powershell
cd content\library\labs\sql_market
python init_db.py
python run_queries.py
python -m unittest -v
```

生成：

- `market.db`：本地 SQLite 数据库。
- 终端中的 6 组查询结果。

`queries.sql` 实际包含 10 条查询。

## 自己打开数据库

推荐使用 DB Browser for SQLite 或 VS Code SQLite Viewer 打开 `market.db`。

也可以使用 Python：

```powershell
python -c "import sqlite3; c=sqlite3.connect('market.db'); print(c.execute('select count(*) from jobs').fetchone())"
```

预期第一项结果为岗位数。

## 练习顺序

1. 先运行 `queries.sql` 中的 10 条 SQL。
2. 对每条查询说出：一行代表什么、过滤条件是什么、聚合口径是什么。
3. 修改薪资条件，观察结果变化。
4. 新增一个岗位和两项技能。
5. 写一条“同时要求 RAG 和 SQL 的岗位”查询。

## 完成标准

- 能解释 `JOIN` 和 `GROUP BY`。
- 能区分岗位数与技能出现次数。
- 能说明平均薪资只是样本描述，不是市场承诺。
- 10 条查询均有结果或合理空结果。

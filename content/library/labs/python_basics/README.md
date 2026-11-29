# Python 零基础跟做实例

这个目录专门给“第一次写 Python”的学习者使用。不需要模型密钥。

## 一条命令看全部结果

```powershell
cd content\library\labs\python_basics
python run_examples.py
python -m unittest -v
```

它会运行三个小例子：

1. 技能匹配：计算已有和缺失技能。
2. CSV 汇总：读取岗位数据，按岗位类型计算薪资。
3. 评测汇总：读取模型输出样例，计算 Schema 合法率和任务通过率。

## 逐个跟做

### 例 1：技能匹配

```powershell
python -c "from skill_matcher import match; print(match({'SQL','RAG','PRD'}, {'SQL','PRD'}))"
```

预期核心结果：

```text
matched=['PRD', 'SQL']
missing=['RAG']
coverage=0.667
```

修改练习：

- 把 `RAG` 加进已有技能，覆盖率应变成 `1.0`。
- 传入空要求集合，覆盖率应为 `0.0`。
- 增加一条单元测试。

### 例 2：CSV 汇总

```powershell
python -c "from csv_summary import summarize; import json; print(json.dumps(summarize('data/jobs.csv'), ensure_ascii=False, indent=2))"
```

观察：

- `salary_low` 和 `salary_high` 如何转成数字。
- 为什么平均薪资需要明确样本范围。
- 不同岗位类型如何分组。

修改练习：

- 新增一行岗位。
- 新增一列 `city`。
- 按城市而不是岗位类型分组。

### 例 3：评测汇总

```powershell
python -c "from prompt_eval import evaluate; import json; print(json.dumps(evaluate('data/eval_results.json'), ensure_ascii=False, indent=2))"
```

观察：

- 输出能解析不代表业务正确。
- 为什么要有 `must_include` 和 `must_not_claim`。
- 一条危险失败如何影响通过判断。

## 预期常见错误

| 错误 | 原因 | 处理 |
|---|---|---|
| `ModuleNotFoundError` | 当前目录不对 | `cd` 到本目录再运行 |
| `FileNotFoundError` | 相对路径从错误目录解析 | 使用 README 中的命令 |
| `KeyError` | JSON/CSV 缺字段 | 检查字段名，增加校验 |
| `UnicodeDecodeError` | 编码不匹配 | CSV/JSON 统一使用 UTF-8 |

## 完成标准

- 三个例子均可运行。
- 当前自动化测试为 8 项。
- 能解释每个函数输入和处理后的输出。
- 至少修改两个输入并观察结果。
- 自己新增一条测试并让全部测试通过。

# 第 5 章　Python 基础与工程习惯

> 学习时间：20-25 小时
> 前置要求：第 2 章
> 本章产出：求职材料分析器、单元测试、错误日志、可复现 README

## 1. Python 学习目标

你不需要等到“学完 Python”才能做 AI 产品。本章只覆盖产品原型需要的基础：

- 变量和类型。
- 条件与循环。
- 列表、字典、集合。
- 函数。
- 文件读写。
- JSON 与 CSV。
- 异常。
- 模块与依赖。
- 类的基本概念。
- HTTP API 调用。
- 测试与日志。

学完后，你能读懂并修改一个数百行的 AI 应用原型。

## 2. 变量和类型

```python
job_title = "AI 产品经理"
salary_low = 18000
requires_coding = True
skills = ["PRD", "RAG", "SQL"]
job = {
    "title": job_title,
    "salary_low": salary_low,
    "requires_coding": requires_coding,
    "skills": skills,
}

print(job["title"])
print(type(salary_low))
```

关键类型：

| 类型 | 例子 | 用途 |
|---|---|---|
| `str` | `"成都"` | 文本 |
| `int` | `18000` | 整数 |
| `float` | `0.78` | 小数 |
| `bool` | `True` | 真/假 |
| `None` | `None` | 没有值 |
| `list` | `["RAG", "SQL"]` | 有序集合 |
| `dict` | `{"city": "成都"}` | 键值结构 |

命名使用英文小写和下划线：`job_title`、`must_have_skills`。不要用 `a`、`b`、`data1` 到处命名。

## 3. 条件和循环

```python
score = 72

if score >= 80:
    level = "高"
elif score >= 60:
    level = "中"
else:
    level = "低"

print(level)
```

遍历：

```python
skills = ["需求分析", "Prompt", "SQL"]

for skill in skills:
    print(skill)
```

带条件：

```python
required = {"需求分析", "SQL", "RAG"}
owned = {"需求分析", "SQL"}

gaps = required - owned
print(gaps)
```

## 4. 函数：让逻辑可测试

```python
def match_skill(required: set[str], owned: set[str]) -> dict:
    matched = required & owned
    missing = required - owned
    score = len(matched) / len(required) if required else 0.0
    return {
        "matched": sorted(matched),
        "missing": sorted(missing),
        "score": round(score, 2),
    }


result = match_skill({"SQL", "RAG"}, {"SQL"})
print(result)
```

好函数：

- 名字表达动作。
- 输入明确。
- 输出可预测。
- 尽量不依赖全局变量。
- 对空值、重复值和异常有定义。

## 5. 列表、字典与文件

### 5.1 JSON

```python
import json
from pathlib import Path

path = Path("job.json")
path.write_text(
    json.dumps({"title": "AI 产品经理"}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

data = json.loads(path.read_text(encoding="utf-8"))
print(data["title"])
```

### 5.2 CSV

```python
import csv

rows = [
    {"company": "A", "title": "AI产品经理", "salary_low": 18000},
    {"company": "B", "title": "数据产品经理", "salary_low": 15000},
]

with open("jobs.csv", "w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
```

读取：

```python
with open("jobs.csv", "r", encoding="utf-8-sig", newline="") as file:
    for row in csv.DictReader(file):
        print(row["title"], row["salary_low"])
```

中文 CSV 在 Windows Excel 中打开时，`utf-8-sig` 通常可以减少乱码。

## 6. 异常处理

错误处理不是把所有代码包进 `try`。

```python
def parse_salary(value: str) -> int | None:
    cleaned = value.strip().replace("K", "000").replace("k", "000")
    try:
        return int(cleaned)
    except ValueError:
        return None
```

原则：

- 只捕获你知道如何处理的异常。
- 错误信息要保留上下文。
- 业务不允许缺失时，不要静默返回默认值。
- 日志里不要写入密钥和敏感个人信息。
- 模型失败时通常应降级到人工，而不是伪造成功。

## 7. 类：理解状态和行为

```python
class EvaluationCounter:
    def __init__(self) -> None:
        self.total = 0
        self.passed = 0

    def record(self, passed: bool) -> None:
        self.total += 1
        if passed:
            self.passed += 1

    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0


counter = EvaluationCounter()
counter.record(True)
counter.record(False)
print(counter.pass_rate())
```

类适合持有状态。不要为了“面向对象”把简单脚本复杂化。

## 8. 调用 HTTP API

### 8.1 GET

```python
import json
from urllib.request import Request, urlopen

url = "https://httpbin.org/get"
request = Request(url, headers={"User-Agent": "ai-pm-learning/1.0"})

with urlopen(request, timeout=10) as response:
    body = response.read().decode("utf-8")
    data = json.loads(body)
    print(data["url"])
```

### 8.2 POST

```python
import json
from urllib.request import Request, urlopen

payload = {"question": "什么是 RAG"}
request = Request(
    "https://httpbin.org/post",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)

with urlopen(request, timeout=10) as response:
    print(response.status)
```

真实模型接口需要：

- 从环境变量读取密钥。
- 设置超时。
- 检查状态码。
- 解析错误响应。
- 限制重试。
- 记录模型名、耗时与 Token，但不记录敏感输入。

## 9. 测试：先测函数，再测模型

使用 Python 内置 `unittest`：

```python
import unittest


def match_skill(required: set[str], owned: set[str]) -> float:
    if not required:
        return 0.0
    return len(required & owned) / len(required)


class TestMatchSkill(unittest.TestCase):
    def test_full_match(self) -> None:
        self.assertEqual(match_skill({"SQL"}, {"SQL"}), 1.0)

    def test_empty_required(self) -> None:
        self.assertEqual(match_skill(set(), {"SQL"}), 0.0)

    def test_partial_match(self) -> None:
        self.assertAlmostEqual(match_skill({"SQL", "RAG"}, {"SQL"}), 0.5)


if __name__ == "__main__":
    unittest.main()
```

运行：

```powershell
python -m unittest -v
```

### 不变量

不只测试“正常返回”，还要测不会改变的业务约束：

- 高风险单据不得自动通过。
- 相同幂等键不得重复执行付款。
- 检索不到资料时必须拒答或转人工。
- 模型输出解析失败时不得伪造成功。

## 10. 项目：求职材料分析器

### 输入

- `jd.txt`：公开岗位描述。
- `profile.json`：

```json
{
  "skills": ["需求分析", "项目管理", "SQL", "报表"],
  "evidence": {
    "需求分析": "完成跨部门流程梳理",
    "SQL": "建立经营分析查询",
    "报表": "设计经营看板"
  }
}
```

### 处理

1. 从 JD 提取关键词。
2. 对比技能。
3. 标出已有证据、部分证据、缺口。
4. 统计覆盖率。
5. 输出 Markdown。

> 覆盖率只是启发式指标，不代表招聘筛选结果。

### 输出

```markdown
# 匹配报告

岗位：
覆盖技能：
缺少技能：
需要核验的经验：
建议补充的证据：
```

### 第一版只使用固定规则

第一版不调用模型，目的是先练：

- 文件读写。
- 数据校验。
- 函数拆分。
- 测试。

第二版再加入模型抽取。这样你可以对比规则版和模型版，解释模型真正带来了什么。

## 11. 代码质量检查

提交前问：

- 输入为空会怎样？
- 文件不存在会怎样？
- 字段缺失会怎样？
- 重复技能会怎样？
- 中英文和大小写如何处理？
- 网络超时会怎样？
- 模型输出不是 JSON 会怎样？
- 脚本能否重复运行？
- README 是否能让别人从零运行？

## 12. 本章练习

### 基础

1. 写函数计算列表平均值，处理空列表。
2. 读取 CSV，按最低薪资排序。
3. 把字典写入 JSON，再读回。
4. 用集合计算技能交集与差集。
5. 捕获文件不存在异常，并输出清晰错误。

### 进阶

1. 实现 `load_profile()`、`extract_skills()`、`compare_skills()`、`render_report()` 四个函数。
2. 为每个函数写至少两个测试。
3. 增加命令行参数：

```powershell
python analyze.py --jd jd.txt --profile profile.json --output report.md
```

4. 用 `logging` 记录开始、耗时、失败原因。

### 反例

回答：

1. 为什么不能用 `except Exception: pass`？
2. 为什么模型输出需要与规则计算分开？
3. 为什么一个匹配分数不能代表招聘结果？
4. 为什么测试不能只覆盖成功案例？

验收：

- `python analyze.py --help` 可用。
- 测试全部通过。
- 错误输入有明确输出。
- README 能复现结果。
- Git 历史至少五次小提交。

# 实例 4　Python 三个小程序

> 目标：从运行现成程序，过渡到自己修改函数和测试。
> 时间：2-3 小时。
> 目录：`labs/python_basics`

## 1. 一次运行

```powershell
cd content\library\labs\python_basics
python run_examples.py
```

三个程序分别是：

- `skill_matcher.py`：技能集合。
- `csv_summary.py`：文件读取、清洗、分组。
- `prompt_eval.py`：JSON 与业务规则。

## 2. 程序一：改技能

运行：

```powershell
python -c "from skill_matcher import match; print(match({'SQL','RAG','PRD'}, {'SQL','PRD'}))"
```

然后把已有技能增加 `RAG`：

```powershell
python -c "from skill_matcher import match; print(match({'SQL','RAG','PRD'}, {'SQL','PRD','RAG'}))"
```

预期覆盖率从 `0.667` 变为 `1.0`。

### 自己写测试

在 `test_examples.py` 增加：

```python
def test_extra_skill_does_not_reduce_coverage(self) -> None:
    result = match({"SQL"}, {"SQL", "RAG"})
    self.assertEqual(result["coverage"], 1.0)
```

## 3. 程序二：改 CSV

打开 `data/jobs.csv`，新增一行。然后：

```powershell
python run_examples.py
```

回答：

1. 哪个分组数量变化？
2. 无效行为什么不进入平均薪资？
3. 如果 `salary_high < salary_low`，当前代码会怎样？

再增加一个测试，验证反向薪资被计为无效。

## 4. 程序三：修一个业务失败

`E004` 实际返回“可以自动付款”，但期望“依据不足并转人工”。

这是危险 badcase。写出三条修改方案：

1. 修改模型输出？
2. 修改 Prompt？
3. 在代码中增加业务规则？

正确答案不是只修测试期望，而是增加业务防护和测试。

## 5. 测试驱动一次修改

先写测试：

```python
def test_payment_without_evidence_requires_human(self) -> None:
    ...
```

再运行，确认失败。然后修改实现，再运行通过。

## 6. 自测

- 变量、列表、字典、集合分别用在哪里？
- 函数输入输出是什么？
- 文件不存在会怎样？
- 空输入会怎样？
- 为什么输出 JSON 仍是字符串？
- 测试覆盖了哪些失败？

## 7. 完成标准

- 8 项测试通过。
- 自己新增至少 2 项测试。
- 能不看代码解释三个程序。
- 能指出一个当前代码未覆盖的边界。

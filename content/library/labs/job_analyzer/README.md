# 求职材料分析器（项目 A）

规则版项目 A 不调用模型，用于练习：

- Python 函数。
- 文件读写。
- 中文关键词匹配。
- 证据对比。
- Markdown 报告。
- 单元测试。

## 运行

```powershell
cd content\library\labs\job_analyzer
python analyze.py --jd examples\jd.txt --profile examples\profile.json --output report.md
python -m unittest -v
```

查看 `report.md`。

随附样本的可复现结果是：

```text
required_skill_count=18
evidenced_skill_count=7
coverage=0.389
```

修改 JD 或个人证据后数字会变化。

## 重要限制

覆盖率只说明“在预设技能表里，有多少技能被岗位文本命中并且有个人证据”。它不是录用概率，不是胜任力总分，也不能代替人工阅读 JD。

## 后续模型版

模型版可以让模型抽取未在词表中出现的能力，但必须：

1. 要求输出 JSON。
2. 校验字段。
3. 证据必须来自输入。
4. 不允许补写用户没有的证据。
5. 与规则版比较，不只保留“看起来更好”的结果。

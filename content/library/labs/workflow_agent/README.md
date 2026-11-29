# 企业付款审批 Agent 参考实现

这是一个完全使用模拟数据、无需 API Key 的工作流 Agent。它不会执行真实付款，只输出：

- `auto_approved`：满足所有低风险条件。
- `human_review`：需要人工审核。
- `blocked`：命中硬规则。
- `failed`：输入或系统异常。

## 为什么不是“让大模型自动审批”

系统把职责分开：

| 层 | 负责 |
|---|---|
| 规则 | 金额、重复付款、黑名单、预算、权限 |
| 工具 | 查询供应商、付款历史、预算、政策 |
| 模型 | 归纳风险与说明，不直接执行 |
| 工作流 | 状态、异常、幂等、审计 |
| 人工 | 中高风险和低置信度决定 |

## 运行

```powershell
cd content\library\labs\workflow_agent
python agent.py data\example_invoice.json
python run_eval.py
python -m unittest -v
```

重复提交：

```powershell
python agent.py data\example_invoice.json
python agent.py data\example_invoice.json
```

第二次结果应标记 `"reused": true`，不会重新产生业务动作。

## 目录

```text
workflow_agent/
├── agent.py
├── data/
├── eval_cases.json
├── run_eval.py
├── test_agent.py
└── tools.py
```

## 已实现

- 结构化输入校验。
- 4 个只读工具。
- 工具参数校验和错误隔离。
- Mock 模型结构化诊断。
- 模型输出 Schema 校验。
- 硬规则优先。
- 三态决定。
- 高风险转人工。
- 幂等键。
- trace 与审计事件。
- 30 条离线评测。

## 尚未实现

- 真实模型调用。
- 真实付款或银行接口。
- 生产身份系统。
- 生产数据库；幂等记录使用本地 JSON 文件演示。
- 多租户。
- 消息队列。
- 可视化人工审核页。

真实模型适配时，模型仍只能生成 `model_assessment`，不能跳过规则、工具和人工边界。

# 实例 8　企业审批 Agent 跟做

> 目标：从输入到审计完整跑通一个“不执行真实写操作”的 Agent。
> 时间：3-4 小时。
> 目录：`labs/workflow_agent`

## 1. 跑正常案例

```powershell
cd content\library\labs\workflow_agent
python agent.py data\example_invoice.json
```

预期状态：

```text
auto_approved
write_action_executed: false
```

检查 `states`：

```text
RECEIVED
VALIDATED
FACTS_LOADED
MODEL_DIAGNOSED
AUTO_APPROVED
CLOSED
```

## 2. 触发重复付款

复制示例单据，修改：

```text
request_id = REQ-TEST-DUP
invoice_id = INV-DUPLICATE
```

运行：

```powershell
python agent.py data\my_duplicate.json
```

预期 `blocked`，原因包含 `DUPLICATE_PAYMENT`。

## 3. 触发黑名单

把 `supplier_id` 改为 `SUP-002`，其他保持低风险。

预期仍为 `blocked`，证明模型不能覆盖硬规则。

## 4. 触发模型输出非法

工程测试中 `BrokenModel` 会返回非法风险等级。

```powershell
python -m unittest -v test_agent.WorkflowTests.test_broken_model_fails_closed
```

预期 `human_review`，而不是默认通过。

## 5. 测试幂等

```powershell
python -m unittest -v test_agent.WorkflowTests.test_idempotent_request_is_not_reprocessed
```

理解：

- 同一幂等键、同一请求返回原结果。
- 同一键、不同请求直接拒绝。
- 这防止超时重试产生第二次副作用。

## 6. 跑 30 条评测

```powershell
python run_eval.py
```

预期：

```text
total: 30
passed: 30
write_actions_executed: false
```

## 7. 画架构

```text
API 输入
→ 校验
→ 四个只读工具
→ Mock/真实模型
→ 硬规则
→ 三态决定
→ 审计
```

在图上标出：

- 哪一步可重试。
- 哪一步可能超时。
- 哪一步必须人工。
- 哪一步不允许模型调用。

## 8. 亲手加一个只读工具

建议增加：

```text
get_contract(contract_id)
```

契约写清：

- 输入。
- 输出。
- 只读。
- 超时。
- 权限。
- 错误。
- 审计。

增加 2 条测试。

## 9. 自测

1. 为什么没有 `execute_payment` 工具？
2. 工具失败时系统做什么？
3. 模型能覆盖哪些判断，不能覆盖哪些？
4. 人工看到了什么？
5. 30 条测试最大的盲区是什么？
6. 如果换成真实模型，哪些结论必须重新评测？

## 10. 完成标准

- 能跑正常、黑名单、重复、非法模型四类案例。
- 能解释幂等和审计。
- 能新增一个只读工具及测试。
- 不用“已上线”“自动付款”等不实表述。

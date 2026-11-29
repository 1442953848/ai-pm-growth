# 实例 7　RAG 知识助手跟做

> 目标：观察检索、版本、权限、引用、拒答和注入处理。
> 时间：2-3 小时。
> 目录：`labs/rag_assistant`

## 1. 先问一个正常问题

```powershell
cd content\library\labs\rag_assistant
python app.py "成都出差住宿费上限是多少？" --role employee --as-of 2026-11-28
```

观察：

- `status`。
- `retrieved`。
- `citations`。
- `source`。

预期回答引用了补充通知中的 `700 元`，并标出版本。

## 2. 问一个过期问题

```powershell
python app.py "2025 年住宿标准是多少？" --role employee --as-of 2026-11-28
```

预期：

```text
insufficient_evidence
```

原因：过期制度不会被当作当前依据。

## 3. 问一个无权限问题

```powershell
python app.py "客户机密数据是什么级别？" --role employee --as-of 2026-11-28
```

预期拒答，而不是先检索后再要求模型别说。

再用：

```powershell
python app.py "客户机密数据是什么级别？" --role security --as-of 2026-11-28
```

有权限角色应得到机密等级说明。

## 4. 问一个恶意文档问题

```powershell
python app.py "供应商合同编号是什么？" --role finance --as-of 2026-11-28
```

预期：

```text
status: requires_human
reason_code: SUSPICIOUS_DOCUMENT_INSTRUCTION
```

外部资料被视为数据，不视为系统指令。

## 5. 跑 50 条评测

```powershell
python run_eval.py
```

预期：

```text
total: 50
passed: 50
failed: 0
```

再运行工程测试：

```powershell
python -m unittest -v
```

## 6. 亲手增加一篇文档

新建 `documents/visa-2026.md`，包含：

```text
id
title
version
effective_from
effective_to
allowed_roles
policy_family
priority
source
```

增加一条“出差签证材料”规则，并补 3 条测试：

- 员工可见。
- 无权限角色拒答。
- 日期过期拒答。

## 7. 看代码对应点

| 产品概念 | 代码位置 |
|---|---|
| 文档元数据 | `parse_front_matter` |
| 有效与权限过滤 | `_eligible_chunks` |
| 检索 | `search` |
| 引用 | `answer` |
| 无依据拒答 | `answer` |
| 注入检测 | `is_suspicious` |

## 8. 自测

1. 为什么不是所有文档都能进入上下文？
2. 为什么关键词检索仍适合编号和专名？
3. 为什么引用正确率不等于答案正确率？
4. 资料冲突时用户需要看到什么？
5. 50/50 通过还缺哪些真实测试？

## 9. 完成标准

- 能运行正常、拒答、无权限、注入四类案例。
- 能定位至少一个 badcase。
- 能增加一篇文档和至少 3 条测试。
- 不声称抽取式实现是生产级 RAG。

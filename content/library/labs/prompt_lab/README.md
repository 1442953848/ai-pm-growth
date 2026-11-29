# Prompt 与结构化输出跟做实例

这个实例让你亲自看到：

- 模糊 Prompt 与改进 Prompt 的差异。
- 为什么模型输出 JSON 后还要做 Schema 和业务校验。
- 如何比较两个 Prompt 版本。
- 没有真实模型密钥时如何用 Mock 先验证评测流程。

## 无密钥运行

```powershell
cd content\library\labs\prompt_lab
python run_prompt.py "差旅住宿上限是多少？" --source "一线城市住宿上限为 600 元。"
python run_eval.py
python -m unittest -v
```

`run_eval.py` 会显示 Prompt v1 与 v2 在同一个测试集上的结果。

## 使用真实模型

准备任意 OpenAI-compatible Chat Completions 服务，不要申请或购买教材强制指定的模型。

在当前 PowerShell 会话设置：

```powershell
$env:MODEL_API_KEY="你的密钥"
$env:MODEL_BASE_URL="https://你的服务地址/v1"
$env:MODEL_NAME="你的模型名"
python run_prompt.py "差评订单如何处理？" --source "高风险订单必须转人工。" --real
```

Windows 当前会话设置可以通过 `Remove-Item Env:MODEL_API_KEY` 清除。不要把密钥写入任何文件。

## 关键文件

| 文件 | 作用 |
|---|---|
| `prompt_v1.txt` | 模糊版本，容易编造 |
| `prompt_v2.txt` | 明确事实、Schema、拒答和人工状态 |
| `eval_set.json` | 正常、缺依据、注入等测试 |
| `evaluator.py` | JSON、字段、必含词和禁止声称 |
| `model_client.py` | Mock 与可选真实 API 适配 |

## 你需要亲手修改

1. 新增一条“资料冲突”测试。
2. 在 Prompt v2 增加一个输出字段 `missing_fields`。
3. 更新 Schema 校验和测试。
4. 比较修改前后结果。

## 完成标准

- 能解释 v2 为什么不是“更长所以更好”。
- 能识别一条 Schema 正确但业务错误的输出。
- 能在没有密钥时运行完整评测。
- 真实模型失败时不会自动返回虚假成功。

# 模型配置与降级

## 在用户界面配置

登录后进入左侧“模型设置”：

1. 选择 Moonshot、OpenAI-compatible 或本地 Ollama。
2. 填写 Base URL 和模型名。
3. 输入自己的 API Key。
4. 保存配置。
5. 点击“测试连接”，确认模型确实可用。

API Key 使用 Fernet 加密后存入服务端数据库，接口只返回 `••••末四位` 掩码。更新配置时密钥留空会保留旧密钥；“改用系统默认”会删除用户自己的配置。

用户配置优先于部署环境变量。因此不同用户可以使用不同供应商和模型。

## 当前实现

以下环节不依赖固定关键词或固定通过按钮：

1. 任务证据评审：模型输出分数、分项证据、缺口和返工动作。
2. 项目成熟度评审：判断是否达到作品集标准。
3. 公开 JD 分析：提取职责、必须能力、隐含要求、差距和面试问题。
4. 今日教练：结合目标、当前任务、能力分数和最近岗位给出行动。

全部判断都经过 Pydantic Schema 校验；失败时自动请求模型修复一次，再失败才降级为规则。

## 部署者提供默认配置

在启动服务前设置：

```powershell
$env:AI_PROVIDER="provider-name"
$env:AI_BASE_URL="https://provider.example/v1"
$env:AI_API_KEY="服务端密钥"
$env:AI_MODEL="model-name"
$env:AI_TIMEOUT_SECONDS="60"
```

然后重启服务。密钥只应在服务端环境变量中，不写入浏览器、源码、日志或数据库。

## Moonshot 兼容配置

```powershell
$env:MOONSHOT_API_KEY="服务端密钥"
$env:MOONSHOT_BASE_URL="https://api.moonshot.cn/v1"
$env:MOONSHOT_MODEL="kimi-k3"
```

如果部署环境检测到 `MOONSHOT_API_KEY`，模型状态会显示对应供应商和模型名。若供应商返回额度、网络或 Schema 错误，界面会明确标记“规则降级”，并显示错误码。

## 关闭模型

```powershell
$env:AI_MODEL_DISABLED="1"
```

用于离线开发、回归测试或临时故障处理。

## 判断记录

每次调用保存：

- 用户、判断类型、任务/项目/JD。
- Prompt 版本。
- provider、model、mode。
- 延迟、Token 和错误码。
- 完整结构化输出。

通过 `GET /api/ai/history` 或产品中的“内容中心 → AI 评审迭代”查看。

## 安全边界

- 模型不能直接改数据库或执行付款。
- 模型不能绕过证据提交、CSRF 和用户权限。
- 模型评审失败不会自动通过。
- 用户修改证据后，旧评审失效，必须重新评审。
- 规则降级结论不计为模型判断。

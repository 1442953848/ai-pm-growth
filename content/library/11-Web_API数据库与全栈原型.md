# 第 11 章　Web、API、数据库与全栈原型

> 学习时间：16-20 小时
> 前置要求：第 5-10 章
> 本章产出：可运行的 Web 产品、API 契约、SQLite 数据层、前后端交互、部署说明

## 1. 一个 Web 产品由什么组成

```text
浏览器
→ HTTPS 请求
→ Web 服务器 / API
→ 业务逻辑
→ 模型 / 工具 / 数据库
→ 响应 JSON
→ 页面展示
```

典型分层：

| 层 | 职责 | 初学者工具 |
|---|---|---|
| 前端 | 输入、展示、状态、交互 | HTML/CSS/JavaScript |
| API | 接收请求、校验、返回 | FastAPI |
| 业务 | 流程、规则、权限、状态 | Python |
| 模型层 | Prompt、输出校验、重试 | 模型适配器 |
| 数据层 | 任务、审计、配置 | SQLite |
| 外部工具 | 查询业务系统 | HTTP API / SDK |

## 2. HTTP

### 方法

| 方法 | 用途 | 是否通常改变状态 |
|---|---|---|
| GET | 查询 | 否 |
| POST | 创建或执行动作 | 是 |
| PUT | 整体替换 | 是 |
| PATCH | 部分更新 | 是 |
| DELETE | 删除 | 是 |

### 请求

```http
POST /api/tasks HTTP/1.1
Host: localhost:8000
Content-Type: application/json
Idempotency-Key: demo-user-001-task-001

{
  "title": "分析政策问题",
  "input": "员工出差住宿上限是多少？"
}
```

### 响应

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "task_id": "task-001",
  "status": "completed",
  "result": "需要补充城市和人员级别。"
}
```

## 3. API 契约

在写代码前定义：

| 接口 | 方法 | 输入 | 输出 | 错误 |
|---|---|---|---|---|
| `/health` | GET | 无 | 服务状态 | 500 |
| `/api/tasks` | POST | title, input, idempotency_key | task_id, status | 400/409/422 |
| `/api/tasks/{id}` | GET | task_id | 任务与结果 | 404 |
| `/api/tasks/{id}/review` | POST | decision, reason | 更新后任务 | 403/409 |

### 契约必须明确

- 字段类型。
- 是否必填。
- 最大长度。
- 枚举。
- 错误码。
- 幂等。
- 权限。
- 版本。

## 4. 前端最低知识

### HTML

```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>政策助手</title>
  </head>
  <body>
    <main>
      <h1>政策助手</h1>
      <label for="question">问题</label>
      <textarea id="question"></textarea>
      <button id="submit">提交</button>
      <p id="status"></p>
      <section id="answer"></section>
    </main>
  </body>
</html>
```

### CSS

```css
body {
  max-width: 760px;
  margin: 40px auto;
  padding: 0 20px;
  font-family: system-ui, sans-serif;
  line-height: 1.6;
}
textarea {
  width: 100%;
  min-height: 120px;
}
button {
  margin-top: 8px;
  padding: 10px 18px;
}
```

### JavaScript

```javascript
const button = document.querySelector("#submit");
const question = document.querySelector("#question");
const status = document.querySelector("#status");
const answer = document.querySelector("#answer");

button.addEventListener("click", async () => {
  button.disabled = true;
  status.textContent = "处理中……";
  answer.textContent = "";

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: question.value }),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "请求失败");
    }
    status.textContent = "完成";
    answer.textContent = data.answer;
  } catch (error) {
    status.textContent = `失败：${error.message}`;
  } finally {
    button.disabled = false;
  }
});
```

前端必须处理：

- 空输入。
- 加载中。
- 成功。
- 错误。
- 超时。
- 重复点击。
- 长输出。
- 引用链接。

## 5. FastAPI 最小 API

安装：

```powershell
python -m pip install fastapi uvicorn
```

代码：

```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="AI PM Demo")


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class AskResponse(BaseModel):
    answer: str
    status: str
    citations: list[str]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    if "付款" in payload.question:
        raise HTTPException(status_code=422, detail="演示版本不处理付款执行")
    return AskResponse(
        answer=f"演示回答：已收到“{payload.question}”",
        status="answered",
        citations=[],
    )
```

运行：

```powershell
python -m uvicorn main:app --reload
```

打开：

- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/health`

`/docs` 自动生成接口页面，是验证契约的好工具。

## 6. SQLite

Python 已内置 SQLite，不需要单独数据库服务。

```python
import sqlite3

connection = sqlite3.connect("app.db")
connection.row_factory = sqlite3.Row

connection.execute(
    """
    CREATE TABLE IF NOT EXISTS tasks (
        task_id TEXT PRIMARY KEY,
        idempotency_key TEXT UNIQUE NOT NULL,
        status TEXT NOT NULL,
        input_text TEXT NOT NULL,
        output_text TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """
)
connection.commit()
```

查询：

```python
row = connection.execute(
    "SELECT task_id, status FROM tasks WHERE task_id = ?",
    ("task-001",),
).fetchone()
```

### SQL 注入

错误：

```python
query = f"SELECT * FROM tasks WHERE task_id = '{task_id}'"
```

正确：

```python
connection.execute(
    "SELECT * FROM tasks WHERE task_id = ?",
    (task_id,),
)
```

参数化查询是基本安全要求。

## 7. 数据模型

毕业项目至少需要：

- `tasks`：输入、状态、输出、时间。
- `tool_calls`：工具、参数摘要、结果摘要、耗时。
- `reviews`：人工决定、原因、审核者。
- `evals`：测试 ID、模型、Prompt 版本、结果。
- `feedback`：用户采纳、修改、投诉。

不要把全部内容塞进一个大 JSON 字段。需要查询、审计和统计的字段应结构化。

## 8. 模型适配层

不要让业务代码直接依赖某一家 SDK。定义统一接口：

```python
from typing import Protocol


class TextModel(Protocol):
    def generate(self, instructions: str, user_input: str) -> str:
        ...


class MockModel:
    def generate(self, instructions: str, user_input: str) -> str:
        if not user_input.strip():
            raise ValueError("input is empty")
        return '{"decision":"human_review","reason":"mock"}'
```

真实模型适配器负责：

- 认证。
- 请求格式。
- 超时。
- 限流。
- Token 统计。
- 错误映射。
- 模型版本。

业务层只关心 `generate()` 的结果和结构化契约。

## 9. 配置与密钥

```python
import os

model_name = os.getenv("MODEL_NAME", "mock")
model_key = os.getenv("MODEL_API_KEY")

if model_name != "mock" and not model_key:
    raise RuntimeError("MODEL_API_KEY is required")
```

`.env`：

```text
MODEL_NAME=mock
MODEL_API_KEY=
MODEL_BASE_URL=
```

真实部署中，使用平台密钥管理，不要用明文环境文件上传到公开仓库。

## 10. 错误处理

统一错误结构：

```json
{
  "error": {
    "code": "MODEL_TIMEOUT",
    "message": "模型响应超时，已转人工复核",
    "retryable": true,
    "trace_id": "..."
  }
}
```

用户需要知道：

- 发生了什么。
- 是否可以重试。
- 是否已经产生副作用。
- 下一步是什么。

不要展示堆栈、密钥或内部路径。

## 11. 鉴权与权限

最小原型可以先用本地单用户，但设计时仍要写：

- 身份。
- 角色。
- 资源权限。
- 操作权限。
- 审计。

权限检查应在服务端，不要只隐藏前端按钮。

## 12. 测试层级

| 测试 | 目的 |
|---|---|
| 单元测试 | 函数、校验、规则 |
| 接口测试 | 输入输出、状态码、幂等 |
| 集成测试 | 模型适配、数据库、工具 |
| 端到端测试 | 浏览器到结果 |
| 离线评测 | AI 质量与风险 |
| 故障演练 | 超时、限流、断网、空检索 |

## 13. 部署

本地：

```powershell
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

部署前：

- 密钥使用平台环境变量。
- 关闭调试信息。
- 数据库备份。
- 健康检查。
- 访问日志。
- 错误告警。
- 并发与超时。
- 成本上限。
- 隐私数据流评审。

初学项目可先部署到免费平台或只提供本地视频演示。不要为了“有链接”上传敏感数据。

## 14. 本章项目

将 RAG 或 Workflow Agent 包装为 Web：

1. 输入页。
2. 加载状态。
3. 结果、引用、状态。
4. 人工审核。
5. 历史任务。
6. `/health`。
7. 至少 5 个 API 测试。

验收：

- 页面不是直接把 API Key 写给浏览器。
- 后端有参数校验。
- 数据库使用参数查询。
- 重复提交不会重复执行。
- 错误显示可理解。
- 页面刷新后任务仍可查。

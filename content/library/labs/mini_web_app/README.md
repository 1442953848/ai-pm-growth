# 可启动 Web 产品跟做实例：岗位匹配助手

这是教材中第一个真正“前端 + 后端 + API + 数据库”的完整实例。

## 启动

```powershell
cd content\library\labs\mini_web_app
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

浏览器打开：

```text
http://127.0.0.1:8000
```

API 文档：

```text
http://127.0.0.1:8000/docs
```

停止服务：在终端按 `Ctrl+C`。

## 测试

```powershell
python -m unittest -v
```

## 页面怎么操作

1. 在 JD 输入框粘贴公开岗位描述。
2. 在技能框输入：`需求分析, PRD, SQL`。
3. 点击“分析匹配”。
4. 查看匹配率、已有技能、缺失技能。
5. 刷新页面，查看最近记录仍在数据库中。

## 实例包含

- HTML/CSS/JavaScript 页面。
- FastAPI HTTP API。
- Pydantic 参数校验。
- SQLite 持久化。
- Idempotency-Key 防重复处理。
- 错误提示。
- API 测试。

## 亲手修改

1. 增加一个“经验年限”输入。
2. 给匹配结果增加“部分具备”状态。
3. 新增删除历史记录接口。
4. 为接口增加分页。
5. 把规则匹配替换为模型抽取，但保留 Schema 校验。

## 常见错误

| 错误 | 原因 | 处理 |
|---|---|---|
| `Address already in use` | 8000 端口被占用 | `--port 8001` |
| `uvicorn` 找不到 | 依赖未安装 | 执行 requirements |
| 页面 404 | 不在 `mini_web_app` 目录启动 | 回到本目录 |
| 419/422 | 输入太短或字段缺失 | 查看 `/docs` 的请求模型 |

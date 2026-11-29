# 实例 9　Web 全栈跟做

> 目标：把一个分析能力变成页面、API、数据库持久化都完整的可演示产品。
> 时间：3-4 小时。
> 目录：`labs/mini_web_app`

## 1. 安装并启动

```powershell
cd content\library\labs\mini_web_app
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

浏览器打开：

```text
http://127.0.0.1:8000
```

如果使用 Codex 终端，服务会持续运行；按 `Ctrl+C` 停止。

## 2. 走一遍用户流程

1. JD 输入：

```text
负责企业知识库、RAG、SQL 指标和 PRD，需要完成需求分析。
```

2. 技能输入：

```text
需求分析, PRD, SQL
```

3. 点击“分析匹配”。

预期：

- 显示匹配率。
- 显示已有技能。
- 显示缺失技能。
- 最近记录出现一行。

## 3. 看 API 文档

打开：

```text
http://127.0.0.1:8000/docs
```

找到 `/api/match`，点击“Try it out”，提交 JSON：

```json
{
  "jd": "要求 RAG、SQL 和 PRD，完成需求分析。",
  "skills": ["SQL"]
}
```

观察请求、响应、422 校验错误。

## 4. 验证幂等

在请求头加入：

```text
Idempotency-Key: my-demo-001
```

相同请求发两次：

- 第一次 `reused=false`。
- 第二次 `run_id` 不变，`reused=true`。

修改 JD 但仍使用同一 Key：

- 预期 409。

## 5. 查看数据库

```powershell
python -c "import sqlite3; c=sqlite3.connect('app.db'); print(c.execute('select count(*) from runs').fetchone()); c.close()"
```

预期第一项为记录数。

## 6. 运行测试

```powershell
python -m unittest -v
```

预期 6 项测试通过。

## 7. 亲手增加一个字段

增加 `experience_years`：

1. Pydantic 请求模型。
2. 前端输入框。
3. SQLite 字段。
4. API 响应。
5. 两条测试。

每一步只改一处，提交一次 Git。

## 8. 自测

1. 前后端如何通信？
2. 为什么密钥不能被前端使用？
3. 为什么 SQL 使用参数化查询？
4. 页面刷新后为什么记录仍在？
5. 如何证明幂等真的生效？
6. 当前项目离生产还缺什么？

## 9. 完成标准

- 页面能操作。
- API 能测试。
- 刷新后数据仍在。
- 重复请求不重复记录。
- 能解释前端、API、数据库和业务逻辑。

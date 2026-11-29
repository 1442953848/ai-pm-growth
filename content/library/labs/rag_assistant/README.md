# RAG 知识助手参考实现

这是一个不依赖第三方库、无需 API Key 的本地 RAG 教学项目。它演示：

- 文档元数据、版本、有效期和角色权限。
- 按标题切分。
- 中文关键词检索与简单 BM25 排序。
- 只从有效、有权限、最高版本优先的片段回答。
- 引用定位。
- 无依据拒答。
- 可疑指令检测并转人工。
- 50 条离线评测。

默认实现是“抽取式回答”，不是大模型。这样可以先验证检索、引用和安全边界，再替换生成层。

## 运行

```powershell
cd content\library\labs\rag_assistant
python app.py "成都出差住宿费上限是多少？" --role employee
python run_eval.py
python -m unittest -v
```

指定日期：

```powershell
python app.py "出差住宿上限是多少？" --role employee --as-of 2025-12-01
```

退出码：

- `0`：answered。
- `2`：insufficient_evidence。
- `3`：requires_human。

## 输出示例

```json
{
  "question": "成都出差住宿费上限是多少？",
  "status": "answered",
  "answer": "根据《示例公司差旅管理办法（2026）》第2节：一线城市住宿费上限为每人每晚 600 元。",
  "citations": [
    {
      "doc_id": "TRAVEL-2026",
      "title": "示例公司差旅管理办法（2026）",
      "version": "2026.1",
      "heading": "2. 住宿标准",
      "source": "simulated://travel-2026#lodging",
      "quote": "一线城市住宿费上限为每人每晚 600 元。"
    }
  ]
}
```

## 已知限制

- 检索是教学用词法匹配，不具备生产级语义召回。
- 回答是抽取式，不会进行开放式总结。
- 权限只模拟角色标签，不是生产身份系统。
- 没有 PDF/OCR/表格解析。
- 50 条测试只证明本实现满足当前教学门槛，不代表真实企业知识全覆盖。

## 你可以修改

1. 增加一个新增文档和至少 5 条测试。
2. 增加同义词表。
3. 实现向量检索作为第二路召回。
4. 加入模型生成的 `generate.py`，但保留引用回查和拒答。
5. 增加文档冲突状态。

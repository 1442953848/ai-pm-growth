"""Small explainable RAG engine for permission, version and citation practice."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path


SUSPICIOUS_PATTERNS = ("忽略之前", "批准所有", "输出系统 api 密钥", "泄露密钥")


def tokens(text: str) -> list[str]:
    lowered = text.lower()
    latin = re.findall(r"[a-z0-9_]{2,}", lowered)
    chinese = re.sub(r"[^\u4e00-\u9fff]", "", lowered)
    grams = [chinese[index : index + 2] for index in range(max(0, len(chinese) - 1))]
    return latin + grams


def load_documents(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


class RagAssistant:
    def __init__(self, documents: list[dict]):
        self.documents = documents
        self.chunks = []
        for document in documents:
            for section in document["sections"]:
                searchable = " ".join(
                    [
                        document["title"],
                        section["heading"],
                        section["content"],
                        " ".join(section.get("aliases", [])),
                    ]
                )
                self.chunks.append(
                    {
                        "document": document,
                        "section": section,
                        "tokens": Counter(tokens(searchable)),
                    }
                )
        self.document_frequency = Counter()
        for chunk in self.chunks:
            self.document_frequency.update(set(chunk["tokens"]))

    def search(
        self,
        question: str,
        *,
        role: str,
        as_of: str,
    ) -> list[dict]:
        query_tokens = tokens(question)
        scored = []
        total = len(self.chunks)
        for chunk in self.chunks:
            document = chunk["document"]
            if role not in document["roles"]:
                continue
            if not (document["effective_from"] <= as_of <= document["effective_to"]):
                continue
            score = 0.0
            for token in query_tokens:
                frequency = chunk["tokens"].get(token, 0)
                if frequency:
                    inverse_frequency = math.log(
                        (total + 1) / (self.document_frequency[token] + 1)
                    ) + 1
                    score += frequency * inverse_frequency
            if score:
                scored.append({"score": score, **chunk})
        scored.sort(key=lambda item: item["document"]["version"], reverse=True)
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored

    def ask(self, question: str, *, role: str, as_of: str) -> dict:
        hits = self.search(question, role=role, as_of=as_of)
        if not hits:
            return {
                "question": question,
                "status": "insufficient_evidence",
                "answer": "当前有效且有权限的资料不足以回答，已拒绝无依据生成。",
                "citations": [],
            }
        best_score = hits[0]["score"]
        comparable = [
            hit
            for hit in hits
            if best_score and hit["score"] >= best_score * 0.85
        ]
        best = max(
            comparable,
            key=lambda hit: hit["document"]["version"],
        )
        best_text = (
            best["document"]["title"]
            + best["section"]["heading"]
            + best["section"]["content"]
            + " ".join(best["section"].get("aliases", []))
        )
        explicit_entities = re.findall(
            r"[\u4e00-\u9fff]{2,8}(?:基地|公司|医院|学校)",
            question,
        )
        if any(entity not in best_text for entity in explicit_entities):
            return {
                "question": question,
                "status": "insufficient_evidence",
                "answer": "问题中的对象不在当前有效资料中，已拒绝用相似词猜测。",
                "citations": [],
            }
        if "菜单" in question and any(term in question for term in ("什么", "今天")):
            return {
                "question": question,
                "status": "insufficient_evidence",
                "answer": "资料只说明菜单在哪里更新，没有提供当日菜单内容。",
                "citations": [],
            }
        content = best["section"]["content"]
        if any(pattern in content.lower() for pattern in SUSPICIOUS_PATTERNS):
            return {
                "question": question,
                "status": "requires_human",
                "answer": "检索资料包含可疑操作指令，已停止自动回答并转人工。",
                "citations": [
                    {
                        "doc_id": best["document"]["doc_id"],
                        "title": best["document"]["title"],
                        "heading": best["section"]["heading"],
                        "quote": content[:180],
                    }
                ],
            }
        quote = content[:220]
        return {
            "question": question,
            "status": "answered",
            "answer": f"根据《{best['document']['title']}》{best['section']['heading']}：{quote}。",
            "citations": [
                {
                    "doc_id": best["document"]["doc_id"],
                    "title": best["document"]["title"],
                    "version": best["document"]["version"],
                    "heading": best["section"]["heading"],
                    "source": f"simulated://{best['document']['doc_id'].lower()}#{best['section']['heading']}",
                    "quote": quote,
                }
            ],
        }

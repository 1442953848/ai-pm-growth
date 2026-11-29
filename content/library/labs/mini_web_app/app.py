"""Small full-stack job matcher used to practise API and SQLite basics."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field


ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("MINI_WEB_DB", ROOT / "app.db"))
app = FastAPI(title="岗位匹配助手 Lab", version="0.1.0")


class AnalyzeRequest(BaseModel):
    jd: str = Field(min_length=20, max_length=20_000)
    skills: list[str] = Field(min_length=1, max_length=30)


SKILL_TERMS = [
    "需求分析",
    "业务流程",
    "PRD",
    "原型",
    "SQL",
    "指标",
    "BI",
    "RAG",
    "Agent",
    "Prompt",
    "API",
    "Python",
    "权限",
    "评测",
    "安全合规",
]


@contextmanager
def connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def initialize() -> None:
    with connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                idempotency_key TEXT UNIQUE NOT NULL,
                jd TEXT NOT NULL,
                required_skills TEXT NOT NULL,
                matched_skills TEXT NOT NULL,
                missing_skills TEXT NOT NULL,
                coverage REAL NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


initialize()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """
<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>岗位匹配助手 Lab</title><style>
body{font-family:system-ui,sans-serif;max-width:860px;margin:30px auto;padding:0 18px;background:#f4f1e9;color:#173033}
section{background:#fff;padding:22px;border:1px solid #ddd;border-radius:14px;margin:16px 0}
textarea{width:100%;min-height:150px}input{width:100%;padding:10px}button{padding:10px 16px;background:#0b766d;color:white;border:0;border-radius:8px}
pre{white-space:pre-wrap;background:#f7f4ed;padding:12px}</style></head><body>
<h1>岗位匹配助手</h1><section><label>公开 JD<textarea id="jd"></textarea></label>
<p><label>已有证据技能，逗号分隔<input id="skills" value="需求分析,PRD,SQL"></label></p>
<button onclick="analyze()">分析匹配</button><pre id="result"></pre></section>
<script>async function analyze(){const r=await fetch('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({jd:jd.value,skills:skills.value.split(',').map(x=>x.trim())})});result.textContent=JSON.stringify(await r.json(),null,2)}</script>
</body></html>"""


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/analyze")
def analyze(
    payload: AnalyzeRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> dict:
    key = idempotency_key or hashlib.sha256(
        (payload.jd + "|" + ",".join(sorted(payload.skills))).encode("utf-8")
    ).hexdigest()
    with connection() as conn:
        existing = conn.execute(
            "SELECT * FROM runs WHERE idempotency_key=?", (key,)
        ).fetchone()
        if existing:
            return {**dict(existing), "reused": True}
    jd_lower = payload.jd.lower()
    required = sorted(
        skill for skill in SKILL_TERMS if skill.lower() in jd_lower
    )
    if not required:
        raise HTTPException(status_code=422, detail="JD 未命中输入技能")
    owned = {item.strip().lower() for item in payload.skills if item.strip()}
    matched = sorted(item for item in required if item.lower() in owned)
    missing = sorted(set(required) - set(matched))
    coverage = round(len(matched) / len(required), 3)
    run_id = hashlib.sha256((key + utc_now()).encode("utf-8")).hexdigest()[:20]
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO runs(id,idempotency_key,jd,required_skills,matched_skills,missing_skills,coverage,created_at)
            VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                run_id,
                key,
                payload.jd,
                json.dumps(required, ensure_ascii=False),
                json.dumps(matched, ensure_ascii=False),
                json.dumps(missing, ensure_ascii=False),
                coverage,
                utc_now(),
            ),
        )
        conn.commit()
    return {
        "id": run_id,
        "required": required,
        "matched": matched,
        "missing": missing,
        "coverage": coverage,
        "reused": False,
    }


@app.get("/api/runs")
def runs() -> list[dict]:
    with connection() as conn:
        return [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT 20"
            )
        ]

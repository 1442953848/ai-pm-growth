"""Automatic industry-intelligence collection from fixed official sources."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from defusedxml import ElementTree as ET

from db import connection

MAX_BYTES = 5_000_000
TIMEOUT_SECONDS = 12
REFRESH_AFTER_SECONDS = 6 * 3600
FETCH_LIMIT_PER_SOURCE = 8

SOURCES = [
    {
        "id": "openai-news",
        "name": "OpenAI News",
        "url": "https://openai.com/news/rss.xml",
        "tier": "A",
    },
    {
        "id": "google-ai",
        "name": "Google AI",
        "url": "https://blog.google/technology/ai/rss/",
        "tier": "A",
    },
    {
        "id": "hugging-face",
        "name": "Hugging Face Blog",
        "url": "https://huggingface.co/blog/feed.xml",
        "tier": "B",
    },
    {
        "id": "github-ai",
        "name": "GitHub AI & ML",
        "url": "https://github.blog/ai-and-ml/feed/",
        "tier": "B",
    },
    {
        "id": "mcp-blog",
        "name": "Model Context Protocol",
        "url": "https://blog.modelcontextprotocol.io/index.xml",
        "tier": "A",
    },
    {
        "id": "bair",
        "name": "Berkeley AI Research",
        "url": "https://bair.berkeley.edu/blog/feed.xml",
        "tier": "B",
    },
]

SKILL_TERMS = {
    "business": [
        "business",
        "workflow",
        "enterprise",
        "process",
        "业务",
        "流程",
        "企业",
        "交付",
    ],
    "discovery": [
        "user",
        "research",
        "customer",
        "interview",
        "用户",
        "访谈",
        "需求",
        "客户",
    ],
    "product": [
        "product",
        "ux",
        "design",
        "application",
        "产品",
        "体验",
        "设计",
        "应用",
    ],
    "data": [
        "data",
        "dataset",
        "sql",
        "metric",
        "benchmark",
        "数据",
        "指标",
        "评测集",
        "基准",
    ],
    "ai": [
        "ai",
        "agent",
        "rag",
        "llm",
        "model",
        "prompt",
        "multimodal",
        "reasoning",
        "模型",
        "智能体",
        "大语言模型",
        "多模态",
        "推理",
    ],
    "engineering": [
        "api",
        "sdk",
        "code",
        "github",
        "mcp",
        "server",
        "python",
        "tool",
        "framework",
        "代码",
        "工具调用",
        "工程",
        "协议",
    ],
    "safety": [
        "security",
        "privacy",
        "risk",
        "evaluation",
        "eval",
        "audit",
        "safety",
        "安全",
        "隐私",
        "风险",
        "评测",
        "审计",
        "合规",
    ],
    "career": [
        "career",
        "portfolio",
        "resume",
        "work",
        "求职",
        "作品集",
        "简历",
        "面试",
    ],
}

SKILL_NAMES = {
    "business": "业务与流程",
    "discovery": "用户与需求",
    "product": "产品定义",
    "data": "数据与指标",
    "ai": "AI 方案",
    "engineering": "工程与开发",
    "safety": "安全与合规",
    "career": "求职与表达",
}

_REFRESH_LOCK = threading.Lock()
_REFRESH_THREAD: threading.Thread | None = None
_SCHEDULER_LOCK = threading.Lock()
_SCHEDULER_STARTED = False
TRUSTED_HOST_SUFFIXES = (
    "openai.com",
    "google.com",
    "blog.google",
    "github.blog",
    "github.com",
    "huggingface.co",
    "hf.co",
    "modelcontextprotocol.io",
    "berkeley.edu",
)


def _validate_feed_url(url: str) -> None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError("情报来源不是有效 HTTP/HTTPS 地址")
    if parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
        raise ValueError("情报来源包含不允许的认证信息或端口")
    if not any(host == suffix or host.endswith(f".{suffix}") for suffix in TRUSTED_HOST_SUFFIXES):
        raise ValueError("情报来源不在固定官方域名白名单")


class TrustedFeedRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_feed_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child_text(element: ET.Element, names: set[str]) -> str:
    for child in element:
        if _local_name(child.tag) in names:
            return "".join(child.itertext()).strip()
    return ""


def _strip_html(value: str) -> str:
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", value, flags=re.I | re.S)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_date(value: str) -> str:
    value = value.strip()
    if not value:
        return datetime.now(timezone.utc).isoformat()
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        parsed = None
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return datetime.now(timezone.utc).isoformat()
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _atom_link(element: ET.Element) -> str:
    for child in element:
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href", "").strip()
        relation = child.attrib.get("rel", "alternate")
        if href and relation in {"alternate", ""}:
            return href
    return ""


def classify_skills(title: str, summary: str) -> tuple[list[str], list[str]]:
    text = f"{title} {summary}".lower()
    matches: list[tuple[str, int]] = []
    keywords: list[str] = []
    for skill_id, terms in SKILL_TERMS.items():
        hits = [term for term in terms if term in text]
        if hits:
            matches.append((skill_id, len(hits)))
            keywords.extend(hits[:4])
    matches.sort(key=lambda item: (-item[1], item[0]))
    return [item[0] for item in matches[:3]], sorted(set(keywords))[:8]


def parse_feed(source: dict, payload: bytes) -> list[dict]:
    root = ET.fromstring(payload)
    nodes = [node for node in root.iter() if _local_name(node.tag) in {"item", "entry"}]
    parsed: list[dict] = []
    for node in nodes[:FETCH_LIMIT_PER_SOURCE]:
        title = _strip_html(_child_text(node, {"title"}))
        summary = _strip_html(
            _child_text(node, {"description", "summary", "content", "encoded"})
        )
        url = _atom_link(node)
        if not url:
            raw_link = _child_text(node, {"link", "id"})
            url = raw_link.strip()
        published = _normalize_date(
            _child_text(node, {"published", "pubdate", "updated", "date"})
        )
        if not title or not url.startswith(("http://", "https://")):
            continue
        skill_ids, matched_keywords = classify_skills(title, summary)
        if not skill_ids:
            skill_ids = ["ai"]
        why = (
            "与"
            + "、".join(SKILL_NAMES.get(item, item) for item in skill_ids)
            + "直接相关，可用于判断最近的技术与产品变化。"
        )
        item_id = hashlib.sha256(
            f"{source['id']}|{url}|{title}".encode("utf-8")
        ).hexdigest()
        parsed.append(
            {
                "id": item_id,
                "source_id": source["id"],
                "source_name": source["name"],
                "source_tier": source.get("tier", "B"),
                "title": title[:300],
                "url": url[:2000],
                "summary": summary[:1200],
                "published_at": published,
                "skill_ids": skill_ids,
                "matched_keywords": matched_keywords,
                "why_relevant": why,
            }
        )
    return parsed


def _fetch_source(source: dict) -> tuple[dict, list[dict]]:
    _validate_feed_url(source["url"])
    request = Request(
        source["url"],
        headers={
            "User-Agent": "AI-PM-Growth/2.0 industry-intelligence",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
        },
    )
    opener = build_opener(TrustedFeedRedirectHandler())
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        raise ValueError(f"HTTP {exc.code}") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ValueError("网络不可用或响应超时") from exc
    if len(raw) > MAX_BYTES:
        raise ValueError("Feed 超过 5MB 限制")
    return source, parse_feed(source, raw)


def refresh_intel() -> dict:
    fetched_at = datetime.now(timezone.utc).isoformat()
    source_status: list[dict] = []
    all_items: list[dict] = []
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as executor:
        futures = {
            executor.submit(_fetch_source, source): source for source in SOURCES
        }
        for future in as_completed(futures):
            source = futures[future]
            try:
                _, items = future.result()
                all_items.extend(items)
                source_status.append(
                    {
                        "id": source["id"],
                        "name": source["name"],
                        "ok": True,
                        "items": len(items),
                        "error": None,
                    }
                )
            except Exception as exc:
                source_status.append(
                    {
                        "id": source["id"],
                        "name": source["name"],
                        "ok": False,
                        "items": 0,
                        "error": str(exc)[:300],
                    }
                )
    success = any(item["ok"] for item in source_status)
    with connection() as conn:
        for item in all_items:
            conn.execute(
                """
                INSERT INTO intel_items(
                    id, source_id, source_name, source_tier, title, url, summary,
                    published_at, fetched_at, skill_ids_json, matched_keywords_json,
                    why_relevant
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(url) DO UPDATE SET
                    title=excluded.title,
                    summary=excluded.summary,
                    published_at=excluded.published_at,
                    fetched_at=excluded.fetched_at,
                    skill_ids_json=excluded.skill_ids_json,
                    matched_keywords_json=excluded.matched_keywords_json,
                    why_relevant=excluded.why_relevant
                """,
                (
                    item["id"],
                    item["source_id"],
                    item["source_name"],
                    item["source_tier"],
                    item["title"],
                    item["url"],
                    item["summary"],
                    item["published_at"],
                    fetched_at,
                    json.dumps(item["skill_ids"], ensure_ascii=False),
                    json.dumps(item["matched_keywords"], ensure_ascii=False),
                    item["why_relevant"],
                ),
            )
        conn.execute(
            """
            INSERT INTO intel_state(key,value,updated_at) VALUES ('source_status',?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
            """,
            (json.dumps(source_status, ensure_ascii=False), fetched_at),
        )
        conn.execute(
            """
            INSERT INTO intel_state(key,value,updated_at) VALUES ('last_attempt_at',?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
            """,
            (fetched_at, fetched_at),
        )
        if success:
            conn.execute(
                """
                INSERT INTO intel_state(key,value,updated_at) VALUES ('last_success_at',?,?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (fetched_at, fetched_at),
            )
        conn.execute(
            """
            DELETE FROM intel_items WHERE id IN (
                SELECT id FROM intel_items ORDER BY published_at DESC LIMIT -1 OFFSET 500
            )
            """
        )
        conn.commit()
    return {
        "ok": success,
        "fetched_at": fetched_at,
        "inserted": len(all_items),
        "sources": source_status,
    }


def _state_values() -> dict[str, str]:
    with connection() as conn:
        rows = conn.execute("SELECT key,value FROM intel_state").fetchall()
    return {row["key"]: row["value"] for row in rows}


def start_background_refresh(force: bool = False) -> bool:
    global _REFRESH_THREAD
    if os.getenv("INTEL_DISABLE_REFRESH", "0") == "1":
        return False
    with _REFRESH_LOCK:
        if _REFRESH_THREAD and _REFRESH_THREAD.is_alive():
            return False
        if not force:
            last = _state_values().get("last_attempt_at")
            if last:
                try:
                    age = (
                        datetime.now(timezone.utc)
                        - datetime.fromisoformat(last)
                    ).total_seconds()
                    if age < REFRESH_AFTER_SECONDS:
                        return False
                except ValueError:
                    pass

        def worker() -> None:
            try:
                refresh_intel()
            finally:
                global _REFRESH_THREAD
                with _REFRESH_LOCK:
                    _REFRESH_THREAD = None

        _REFRESH_THREAD = threading.Thread(
            target=worker,
            name="intel-refresh",
            daemon=True,
        )
        _REFRESH_THREAD.start()
        return True


def start_refresh_scheduler() -> bool:
    global _SCHEDULER_STARTED
    if os.getenv("INTEL_DISABLE_REFRESH", "0") == "1":
        return False
    with _SCHEDULER_LOCK:
        if _SCHEDULER_STARTED:
            return False

        def worker() -> None:
            while True:
                start_background_refresh(force=False)
                time.sleep(30 * 60)

        threading.Thread(
            target=worker,
            name="intel-scheduler",
            daemon=True,
        ).start()
        _SCHEDULER_STARTED = True
        return True


def intel_snapshot(
    *,
    limit: int = 30,
    skill_id: str | None = None,
    allow_refresh: bool = True,
) -> dict:
    if allow_refresh:
        start_background_refresh(force=False)
    query = "SELECT * FROM intel_items"
    params: list[object] = []
    if skill_id:
        query += " WHERE skill_ids_json LIKE ?"
        params.append(f'%"{skill_id}"%')
    query += " ORDER BY published_at DESC LIMIT ?"
    params.append(limit)
    with connection() as conn:
        rows = conn.execute(query, params).fetchall()
        state = {
            row["key"]: row["value"]
            for row in conn.execute("SELECT key,value FROM intel_state").fetchall()
        }
    source_status = []
    if state.get("source_status"):
        try:
            source_status = json.loads(state["source_status"])
        except json.JSONDecodeError:
            source_status = []
    refreshing = bool(_REFRESH_THREAD and _REFRESH_THREAD.is_alive())
    return {
        "items": [
            {
                **dict(row),
                "skill_ids": json.loads(row["skill_ids_json"]),
                "matched_keywords": json.loads(row["matched_keywords_json"]),
            }
            for row in rows
        ],
        "last_success_at": state.get("last_success_at"),
        "last_attempt_at": state.get("last_attempt_at"),
        "refreshing": refreshing,
        "sources": source_status or [
            {"id": item["id"], "name": item["name"], "ok": None, "items": 0, "error": None}
            for item in SOURCES
        ],
    }

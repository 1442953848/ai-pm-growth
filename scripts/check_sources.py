"""Check registered public sources without bypassing access controls."""

from __future__ import annotations

import argparse
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "content" / "source_registry.json"
DEFAULT_OUTPUT = ROOT / "content" / "library" / "更新"


def page_title(text: str) -> str | None:
    match = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    if not match:
        return None
    return re.sub(
        r"\s+",
        " ",
        html.unescape(re.sub(r"<[^>]+>", " ", match.group(1))),
    ).strip()[:200]


def check_one(source: dict) -> dict:
    result = {
        "id": source["id"],
        "name": source["name"],
        "tier": source.get("tier"),
        "cadence": source.get("cadence"),
        "url": source["url"],
        "ok": False,
        "status_code": None,
        "final_url": None,
        "content_type": None,
        "bytes": 0,
        "title": None,
        "error": None,
    }
    try:
        with httpx.Client(
            follow_redirects=True,
            timeout=httpx.Timeout(20, connect=10),
            headers={
                "User-Agent": "AI-PM-Growth/0.1 source-check",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.5",
            },
        ) as client:
            response = client.get(source["url"])
        result.update(
            status_code=response.status_code,
            final_url=str(response.url),
            content_type=response.headers.get("content-type"),
            bytes=len(response.content),
            title=page_title(response.text[:300_000]),
            ok=200 <= response.status_code < 400,
        )
        if response.status_code >= 400:
            result["error"] = f"HTTP {response.status_code}"
    except httpx.HTTPError as exc:
        result["error"] = f"{type(exc).__name__}: {str(exc)[:240]}"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Check registered public sources")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
    )
    parser.add_argument(
        "--date",
        default=datetime.now(timezone.utc).date().isoformat(),
    )
    args = parser.parse_args()
    sources = json.loads(REGISTRY.read_text(encoding="utf-8"))
    results = []
    with ThreadPoolExecutor(max_workers=min(8, len(sources))) as executor:
        futures = {executor.submit(check_one, source): source for source in sources}
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda item: (item["tier"] or "Z", item["id"]))
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "source_count": len(sources),
        "accessible_count": sum(item["ok"] for item in results),
        "results": results,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    target = args.output_dir / f"source-check-{args.date}.json"
    target.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for item in results:
        status = item["status_code"] if item["ok"] else item["error"]
        print(f"{item['tier']} {item['id']}: {status}")
    print(
        f"source check: {report['accessible_count']}/{report['source_count']} accessible"
    )
    print(f"report: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

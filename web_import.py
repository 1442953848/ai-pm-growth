"""Safe public HTML importer for job descriptions."""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_BYTES = 1_000_000
TIMEOUT_SECONDS = 12


class ImportErrorSafe(ValueError):
    pass


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return
        if self.in_title:
            self.title_parts.append(text)
        elif not self.skip_depth:
            self.parts.append(text)


def validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ImportErrorSafe("只支持 http/https 公开网页")
    if not parsed.hostname:
        raise ImportErrorSafe("URL 缺少主机名")
    if parsed.username or parsed.password:
        raise ImportErrorSafe("URL 不能包含登录信息")
    if parsed.port not in {None, 80, 443}:
        raise ImportErrorSafe("只允许标准 HTTP/HTTPS 端口")
    try:
        results = socket.getaddrinfo(parsed.hostname, parsed.port or 443)
    except socket.gaierror as exc:
        raise ImportErrorSafe("无法解析网址") from exc
    for result in results:
        address = ipaddress.ip_address(result[4][0])
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
        ):
            raise ImportErrorSafe("为安全起见，不允许访问本机、内网或保留地址")


class SafeRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_public_html(url: str) -> tuple[str, str]:
    validate_public_url(url)
    request = Request(
        url,
        headers={
            "User-Agent": "AI-PM-Growth/1.0 public job importer",
            "Accept": "text/html,application/xhtml+xml",
        },
    )
    opener = build_opener(SafeRedirectHandler())
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                raise ImportErrorSafe("目标不是 HTML 页面")
            raw = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        raise ImportErrorSafe(f"网页返回 HTTP {exc.code}") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise ImportErrorSafe("网页无法访问或响应超时") from exc
    if len(raw) > MAX_BYTES:
        raise ImportErrorSafe("网页超过 1MB 限制")
    charset = "utf-8"
    match = re.search(r"charset=([\w-]+)", content_type, re.I)
    if match:
        charset = match.group(1)
    try:
        html_text = raw.decode(charset, errors="replace")
    except LookupError:
        html_text = raw.decode("utf-8", errors="replace")
    extractor = TextExtractor()
    extractor.feed(html_text)
    content = "\n".join(extractor.parts)
    content = re.sub(r"\n{3,}", "\n\n", content).strip()
    title = " ".join(extractor.title_parts).strip()[:300]
    if len(content) < 50:
        raise ImportErrorSafe("网页没有可提取的公开文本")
    return title, content[:100_000]

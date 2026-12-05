"""Fetch a job description from a URL.

Two concerns are handled here rather than in the node:

* SSRF: only public http(s) hosts are fetched, and every redirect hop is
  re-validated (a redirect is the classic way around a first-hop check).
* HTML -> text: a tiny stdlib parser keeps the dependency surface small and
  avoids pulling in readability/trafilatura just for a JD page.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx

from .pdf import normalize_text


class FetchError(RuntimeError):
    """Raised when a JD page cannot be fetched or contains no usable text."""


_BLOCK_TAGS = {
    "p",
    "div",
    "section",
    "article",
    "li",
    "ul",
    "ol",
    "br",
    "tr",
    "table",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "blockquote",
    "pre",
}
_SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data.strip():
            self.parts.append(data)

    def text(self) -> str:
        return normalize_text("".join(self.parts))


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html or "")
    parser.close()
    return parser.text()


def _title_of(html: str) -> str:
    match = re.search(r"<title[^>]*>(.*?)</title>", html or "", re.IGNORECASE | re.DOTALL)
    if not match:
        return ""
    return normalize_text(re.sub(r"\s+", " ", match.group(1)))[:120]


def ensure_public_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise FetchError("只支持 http/https 链接")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise FetchError("链接缺少主机名")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
        raise FetchError("不允许抓取本机或内网地址")

    default_port = 443 if parsed.scheme == "https" else 80
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, parsed.port or default_port)}
    except socket.gaierror as exc:
        raise FetchError(f"无法解析域名：{host}") from exc

    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise FetchError("不允许抓取内网/保留地址")
    return url


def fetch_page_text(
    url: str,
    *,
    timeout_s: float = 20.0,
    max_bytes: int = 3_000_000,
) -> str:
    """Download a public page and return its visible text.

    Redirects are followed manually (max 3) so each hop passes the SSRF check.
    """
    current = url.strip()
    if not current:
        raise FetchError("链接为空")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 JobFitAgent/0.1"
        ),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }

    with httpx.Client(timeout=timeout_s, headers=headers, follow_redirects=False) as client:
        for _ in range(4):
            _ensure_public_url(current)
            try:
                with client.stream("GET", current) as response:
                    if response.is_redirect:
                        location = response.headers.get("location")
                        if not location:
                            raise FetchError("重定向缺少 Location")
                        current = str(response.url.join(location))
                        continue

                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "")
                    if "html" not in content_type and "text" not in content_type:
                        raise FetchError(f"链接不是网页内容（Content-Type: {content_type}）")

                    buffer = bytearray()
                    for chunk in response.iter_bytes():
                        buffer.extend(chunk)
                        if len(buffer) > max_bytes:
                            break
                    encoding = response.charset_encoding or "utf-8"
                    break
            except httpx.HTTPStatusError as exc:
                raise FetchError(f"抓取失败：HTTP {exc.response.status_code}") from exc
            except httpx.HTTPError as exc:
                raise FetchError(f"抓取失败：{type(exc).__name__}: {exc}") from exc
        else:
            raise FetchError("重定向次数过多")

    try:
        html = bytes(buffer).decode(encoding, errors="ignore")
    except LookupError:
        html = bytes(buffer).decode("utf-8", errors="ignore")

    text = html_to_text(html)
    title = _title_of(html)
    if len(text) < 80:
        raise FetchError("页面正文过短，可能是动态渲染页面；请直接粘贴 JD 文本")

    return f"岗位来源：{current}\n页面标题：{title}\n\n{text}" if title else f"岗位来源：{current}\n\n{text}"
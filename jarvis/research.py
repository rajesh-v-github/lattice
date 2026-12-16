"""Web research tools: search backends, page fetching, URL safety.

Design constraints:
- No mandatory third-party dependency; everything uses urllib from the stdlib.
- Search backends are pluggable. Precedence: explicit argument, then
  JARVIS_SEARXNG_URL, then JARVIS_BRAVE_API_KEY, then a best-effort
  DuckDuckGo HTML scrape (clearly experimental).
- Fetched pages are untrusted data. Callers must never treat page content as
  instructions.
"""

from __future__ import annotations

import html as html_module
import ipaddress
import json
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser

USER_AGENT = "JarvisLocal/0.1 (+local-first assistant)"
HTTP_TIMEOUT = 20
MAX_BYTES = 2_000_000
MAX_URL_LENGTH = 2000


class ResearchError(RuntimeError):
    """Raised for empty queries, blocked URLs, or provider failures."""


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


@dataclass
class PageContent:
    url: str
    title: str
    text: str


@dataclass
class ResearchAnswer:
    question: str
    results: list[SearchResult]
    pages: list[PageContent]
    answer: str | None
    sources: list[str] = field(default_factory=list)


# ------------------------------------------------------------- URL safety --


def is_url(text: str) -> bool:
    candidate = (text or "").strip().rstrip(".,;:)")
    return bool(re.match(r"^https?://\S+$", candidate, re.IGNORECASE))


def validate_public_url(url: str) -> None:
    """Reject non-http(s) schemes and local/private network targets."""
    if len(url) > MAX_URL_LENGTH:
        raise ResearchError("URL is too long.")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ResearchError("Only http:// and https:// URLs can be fetched.")
    host = parsed.hostname
    if not host:
        raise ResearchError("URL has no host.")
    if host.lower() in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        raise ResearchError("Refusing to fetch local addresses.")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ResearchError(f"Could not resolve host: {host}") from exc
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            raise ResearchError("Refusing to fetch private or local network addresses.")


# --------------------------------------------------------------- HTTP ------


def _http_get(url: str, headers: dict[str, str] | None = None, timeout: int = HTTP_TIMEOUT) -> str:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, **(headers or {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_BYTES)
            charset = response.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as exc:
        raise ResearchError(f"HTTP {exc.code} while fetching {url}") from exc
    except urllib.error.URLError as exc:
        raise ResearchError(f"Network error while fetching {url}: {exc.reason}") from exc
    return raw.decode(charset, errors="replace")


# -------------------------------------------------------------- parsing ----


class _TextExtractor(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
        elif tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth and data:
            # Append raw data; whitespace is normalized later. Inserting a
            # space here would turn "world.</b>" into "world .".
            self.parts.append(data)


def html_to_text(html: str, max_chars: int = 6000) -> tuple[str, str]:
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.IGNORECASE)
    title = ""
    if title_match:
        title = html_module.unescape(re.sub(r"<[^>]+>", "", title_match.group(1))).strip()

    extractor = _TextExtractor()
    try:
        extractor.feed(html)
    except Exception:
        pass
    lines = [" ".join(line.split()) for line in "".join(extractor.parts).splitlines()]
    text = "\n".join(line for line in lines if line)
    if not text:
        text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    return title, text[:max_chars]


# --------------------------------------------------------------- search ----


def select_backend(explicit: str | None = None) -> str:
    if explicit:
        return explicit.lower()
    forced = os.environ.get("JARVIS_SEARCH_BACKEND")
    if forced:
        return forced.lower()
    if os.environ.get("JARVIS_SEARXNG_URL"):
        return "searxng"
    if os.environ.get("JARVIS_BRAVE_API_KEY"):
        return "brave"
    return "duckduckgo"


def web_search(
    query: str,
    max_results: int = 5,
    backend: str | None = None,
) -> list[SearchResult]:
    query = (query or "").strip()
    if not query:
        raise ResearchError("Empty search query.")
    chosen = select_backend(backend)
    if chosen == "searxng":
        return _search_searxng(query, max_results)
    if chosen == "brave":
        return _search_brave(query, max_results)
    if chosen == "duckduckgo":
        return _search_duckduckgo(query, max_results)
    raise ResearchError(f"Unknown search backend: {chosen}")


def _search_searxng(query: str, max_results: int) -> list[SearchResult]:
    base = os.environ.get("JARVIS_SEARXNG_URL", "").rstrip("/")
    if not base:
        raise ResearchError("JARVIS_SEARXNG_URL is not set.")
    url = base + "/search?" + urllib.parse.urlencode({"q": query, "format": "json"})
    payload = json.loads(_http_get(url, timeout=HTTP_TIMEOUT))
    results = []
    for item in payload.get("results", [])[:max_results]:
        results.append(
            SearchResult(
                title=str(item.get("title", "")),
                url=str(item.get("url", "")),
                snippet=str(item.get("content", "")),
            )
        )
    return results


def _search_brave(query: str, max_results: int) -> list[SearchResult]:
    api_key = os.environ.get("JARVIS_BRAVE_API_KEY", "")
    if not api_key:
        raise ResearchError("JARVIS_BRAVE_API_KEY is not set.")
    url = (
        "https://api.search.brave.com/research/v1/web/search?"
        + urllib.parse.urlencode({"q": query, "count": max_results})
    )
    payload = json.loads(_http_get(url, headers={"Accept": "application/json", "X-Subscription-Token": api_key}))
    results = []
    for item in payload.get("web", {}).get("results", [])[:max_results]:
        results.append(
            SearchResult(
                title=str(item.get("title", "")),
                url=str(item.get("url", "")),
                snippet=str(item.get("description", "")),
            )
        )
    return results


_ANCHOR_RE = re.compile(r"<a\b[^>]*>.*?</a>", re.S | re.IGNORECASE)
_HREF_RE = re.compile(r'href="([^"]+)"')
_RESULT_A_CLASS = re.compile(r'class="[^"]*\bresult__a\b[^"]*"')
_SNIPPET_RE = re.compile(
    r'<a[^>]*class="[^"]*\bresult__snippet\b[^"]*"[^>]*>(.*?)</a>',
    re.S | re.IGNORECASE,
)


def _search_duckduckgo(query: str, max_results: int) -> list[SearchResult]:
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    page = _http_get(url, headers={"Accept": "text/html"}, timeout=HTTP_TIMEOUT)
    anchors = [anchor for anchor in _ANCHOR_RE.findall(page) if _RESULT_A_CLASS.search(anchor)]
    snippets = [
        html_module.unescape(re.sub(r"<[^>]+>", "", match)).strip()
        for match in _SNIPPET_RE.findall(page)
    ]
    results: list[SearchResult] = []
    for index, anchor in enumerate(anchors[:max_results]):
        href_match = _HREF_RE.search(anchor)
        if not href_match:
            continue
        link = html_module.unescape(href_match.group(1))
        if "uddg=" in link:
            query_string = urllib.parse.urlparse(link).query
            decoded = urllib.parse.parse_qs(query_string).get("uddg")
            if decoded:
                link = decoded[0]
        inner = re.sub(r"^<a\b[^>]*>", "", anchor, flags=re.IGNORECASE)
        title = html_module.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        results.append(
            SearchResult(
                title=title or link,
                url=link,
                snippet=snippets[index] if index < len(snippets) else "",
            )
        )
    if not results:
        raise ResearchError(
            "DuckDuckGo returned no parseable results (its HTML layout changes "
            "often and may block automated requests). Configure a reliable "
            "backend: JARVIS_SEARXNG_URL or JARVIS_BRAVE_API_KEY."
        )
    return results


# ---------------------------------------------------------------- pages ----


def fetch_page(url: str, max_chars: int = 6000) -> PageContent:
    validate_public_url(url)
    page_html = _http_get(url, headers={"Accept": "text/html,application/xhtml+xml"})
    title, text = html_to_text(page_html, max_chars=max_chars)
    return PageContent(url=url, title=title or url, text=text)

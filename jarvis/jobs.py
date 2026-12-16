"""Job-search specialist: finds openings across public portals and company boards.

The specialist reuses the research layer's search backend and page fetcher, so
it inherits the same keyless/self-hosted provider precedence and never adds a
cloud dependency. It never claims a private LinkedIn API: results are surfaced
from public search pages, company career sites and ATS feeds (Greenhouse,
Lever, Ashby), and LinkedIn listings appear only when a search engine indexes
them.

A query can be as short as "python jobs in Hyderabad" or as detailed as a
profile description ("5 years Django, REST APIs, looking for a remote senior
role"). When a local resume file is named, its strongest terms are folded into
the query.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .delegation import DelegatedResponse
from .research import PageContent, SearchResult, fetch_page, web_search

JOB_PATTERNS = re.compile(
    r"\b(?:jobs?|vacanc(?:y|ies)|openings?|hiring|recruit(?:er|ment)?|"
    r"job\s+(?:search|board|listing)|work\s+opportunit(?:y|ies)|apply\s+for)\b",
    re.IGNORECASE,
)

# Portal-specific queries are tried first because they surface postings that
# generic engines bury; the plain query is the fallback when all fail.
PORTAL_QUERIES = (
    "site:linkedin.com/jobs",
    "site:indeed.com",
    "site:glassdoor.com",
    "site:greenhouse.io",
    "site:jobs.lever.co",
    "site:ashbyhq.com",
    "site:wellfound.com",
)

JOB_HOST_MARKERS = (
    "linkedin.com/jobs",
    "indeed.com",
    "glassdoor.com",
    "greenhouse.io",
    "jobs.lever.co",
    "ashbyhq.com",
    "wellfound.com",
    "ycombinator.com/jobs",
    "workatastartup.com",
    "careers.",
    "/careers/",
    "/jobs/",
    "/job/",
)

STOPWORDS = frozenset(
    """
    a an and are as at be been being by for from has have how in into is it its
    me my of on or our so than that the their them then there these they this to
    up was we were what when where which who will with you your i'm i've im
    about above after again against all am any because before below between both
    could did do does doing down during each few further here more most other
    out over own should some such only also just now very can may might must
    please find looking look want need seeking search
    """.split()
)


@dataclass
class JobOpening:
    title: str
    company: str = ""
    location: str = ""
    url: str = ""
    snippet: str = ""
    posted: str = ""

    def key(self) -> str:
        return _normalize_url(self.url) or f"{self.title.lower()}|{self.company.lower()}"


def _normalize_url(url: str) -> str:
    try:
        parsed = urlparse(url or "")
    except ValueError:
        return ""
    if not parsed.scheme or not parsed.netloc:
        return ""
    path = parsed.path.rstrip("/")
    return f"{parsed.netloc.lower()}{path}"


def _is_job_url(url: str) -> bool:
    lowered = (url or "").lower()
    return any(marker in lowered for marker in JOB_HOST_MARKERS)


def _clean(text: str, limit: int = 220) -> str:
    collapsed = re.sub(r"\s+", " ", text or "").strip()
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1].rstrip(" ,;:-") + "…"


def _resume_terms(path: str, limit: int = 8) -> list[str]:
    """Pull the most distinctive terms out of a local resume file."""
    try:
        target = Path(path).expanduser()
        if not target.is_file():
            return []
        if target.suffix.lower() == ".pdf":
            return []
        text = target.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    words = re.findall(r"[A-Za-z][A-Za-z0-9+#.\-]{2,}", text.lower())
    counts: dict[str, int] = {}
    for word in words:
        if word in STOPWORDS:
            continue
        counts[word] = counts.get(word, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [word for word, _ in ranked[:limit]]


def _parse_location(text: str) -> tuple[str, str]:
    """Split an optional location out of a query."""
    remote = bool(re.search(r"\b(?:remote|wfh|work\s+from\s+home)\b", text, re.IGNORECASE))
    match = re.search(
        r"\b(?:in|near|around|within)\s+([A-Za-z][A-Za-z .'\-]{1,40}?)(?:\s+(?:jobs?|openings?|roles?|hiring|positions?))?\s*$",
        text,
        re.IGNORECASE,
    )
    if match:
        location = match.group(1).strip(" .,-")
        if location.lower() in {"me", "here", "us"}:
            location = ""
        return location, remote
    return "", remote


def _profile_keywords(text: str, location: str) -> str:
    cleaned = JOB_PATTERNS.sub(" ", text)
    cleaned = re.sub(
        r"\b(?:find|look|search|show|get|list|want|need|please|any|me|jobs?|"
        r"what|are|there|for|is|the|a|an)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\b(?:in|near|around|within)\s+([A-Za-z][^,.;]*)", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(?:remote|wfh|work\s+from\s+home)\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;:-")
    cleaned = re.sub(r"\s*\b(?:near|for|with|about|of|in|on)\s*$", "", cleaned)
    if location:
        cleaned = cleaned.replace(location, " ")
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;:-")
    return cleaned or "job"


def _queries(profile: str, location: str, remote: bool) -> list[str]:
    base = " ".join(part for part in (profile, location) if part)
    if remote:
        base = f"{base} remote"
    queries = [f"{base} jobs"]
    for marker in PORTAL_QUERIES[:4]:
        queries.append(f"{marker} {base}")
    # De-duplicate while preserving order.
    seen: set[str] = set()
    ordered = []
    for query in queries:
        key = query.lower()
        if key not in seen:
            seen.add(key)
            ordered.append(query)
    return ordered


def _jsonld_jobs(html: str) -> list[dict]:
    """Extract JobPosting objects embedded as JSON-LD in job pages."""
    found: list[dict] = []
    for marker in re.finditer(r'"@type"\s*:\s*"JobPosting"', html):
        start = html.rfind("{", 0, marker.start())
        if start < 0:
            continue
        depth = 0
        end = None
        for index in range(start, len(html)):
            char = html[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        if end is None:
            continue
        try:
            payload = json.loads(html[start:end])
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            found.append(payload)
    return found


def _from_payload(payload: dict, fallback_url: str = "") -> JobOpening:
    def first(*keys):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, dict):
                for nested in ("name", "url"):
                    if isinstance(value.get(nested), str) and value[nested]:
                        return value[nested]
            elif isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    title = first("title", "name") or "Untitled opening"
    company = first("hiringOrganization", "company") or ""
    location = ""
    place = payload.get("jobLocation")
    if isinstance(place, list):
        place = place[0] if place else None
    if isinstance(place, dict):
        location = ", ".join(
            part
            for part in (place.get("addressLocality"), place.get("addressRegion"))
            if isinstance(part, str) and part
        )
    elif isinstance(place, str):
        location = place
    posted = first("datePosted", "datePublished", "uploadDate")
    description = payload.get("description") or ""
    snippet = re.sub(r"<[^>]+>", " ", description)
    return JobOpening(
        title=_clean(title, 120),
        company=_clean(company, 80),
        location=_clean(location, 80),
        url=payload.get("url") or fallback_url,
        snippet=_clean(snippet, 200),
        posted=_clean(posted, 40),
    )


def _from_search(results: list[SearchResult]) -> list[JobOpening]:
    openings: list[JobOpening] = []
    for result in results:
        if not _is_job_url(result.url):
            continue
        openings.append(
            JobOpening(
                title=_clean(result.title, 120),
                snippet=_clean(result.snippet, 200),
                url=result.url,
            )
        )
    return openings


def _merge(primary: list[JobOpening], extra: list[JobOpening]) -> list[JobOpening]:
    merged: dict[str, JobOpening] = {}
    for opening in [*primary, *extra]:
        if not opening.title and not opening.url:
            continue
        key = opening.key()
        existing = merged.get(key)
        if existing is None:
            merged[key] = opening
            continue
        # Prefer structured fields; keep the first non-empty value otherwise.
        merged[key] = JobOpening(
            title=existing.title or opening.title,
            company=existing.company or opening.company,
            location=existing.location or opening.location,
            url=existing.url or opening.url,
            snippet=existing.snippet or opening.snippet,
            posted=existing.posted or opening.posted,
        )
    return list(merged.values())


def search_jobs(
    profile: str,
    location: str = "",
    remote: bool = False,
    limit: int = 5,
    *,
    searcher=web_search,
    fetcher=fetch_page,
) -> tuple[list[JobOpening], list[str]]:
    """Search portals, then enrich the best pages with structured data."""
    if not profile.strip():
        return [], []
    queries = _queries(profile, location, remote)
    results: list[SearchResult] = []
    errors: list[str] = []
    for query in queries[:5]:
        try:
            results.extend(searcher(query, max_results=2))
        except Exception as exc:  # provider outage must not abort the search
            errors.append(str(exc))
        if len(results) >= 10:
            break

    from_search = _from_search(results)
    structured: list[JobOpening] = []
    fetched_urls: list[str] = []
    for result in results:
        if len(structured) >= limit or len(fetched_urls) >= 3:
            break
        if not _is_job_url(result.url) or result.url in fetched_urls:
            continue
        fetched_urls.append(result.url)
        try:
            page: PageContent = fetcher(result.url, max_chars=8000)
        except Exception:
            continue
        for payload in _jsonld_jobs(page.text):
            structured.append(_from_payload(payload, fallback_url=result.url))
        if not structured:
            structured.append(
                JobOpening(
                    title=page.title or result.title,
                    snippet=_clean(page.text, 200),
                    url=result.url,
                )
            )

    merged = _merge(structured or from_search, from_search)
    merged.sort(key=lambda item: (bool(item.company), bool(item.location), bool(item.posted)))
    return merged[:limit], errors


def _format(profile: str, openings: list[JobOpening]) -> str:
    if not openings:
        return (
            f"No openings surfaced for “{profile}”. Try broader keywords, a different "
            "city, or 'remote' to widen the net."
        )
    lines = [f"Found {len(openings)} openings matching “{profile}”:"]
    for index, opening in enumerate(openings, start=1):
        detail = " — ".join(part for part in (opening.title, opening.company, opening.location) if part)
        lines.append(f"{index}. {detail}")
        if opening.posted:
            lines.append(f"   Posted: {opening.posted}")
        if opening.snippet:
            lines.append(f"   {opening.snippet}")
        if opening.url:
            lines.append(f"   {opening.url}")
    lines.append("")
    lines.append(
        "Results come from public job boards and company career pages; LinkedIn "
        "limits automated access, so some listings surface only via search snippets."
    )
    return "\n".join(lines)


class JobSeekerSpecialist:
    """Handles job-search requests; returns openings with links and snippets."""

    name = "jobs"

    def __init__(self, config=None, searcher=web_search, fetcher=fetch_page):
        self.config = config
        self._searcher = searcher
        self._fetcher = fetcher

    def handles(self, text: str) -> bool:
        return bool(JOB_PATTERNS.search(text or ""))

    def execute(
        self,
        text: str,
        speak_output: bool = False,
        assume_yes: bool = False,
    ) -> DelegatedResponse:
        query = (text or "").strip()
        location, remote = _parse_location(query)
        profile = _profile_keywords(query, location)

        resume_match = re.search(
            r"(?:resume|cv|portfolio)\s*(?:file|at|:)?\s*([^\s,;]+\.(?:pdf|txt|md|json|csv))",
            query,
            re.IGNORECASE,
        )
        if resume_match:
            terms = _resume_terms(resume_match.group(1))
            if terms:
                profile = f"{profile} {' '.join(terms)}".strip()

        if not profile or len(profile.split()) < 2:
            return DelegatedResponse(
                text="What role should I look for — and in which city or remotely? "
                "For example: “senior python jobs in Hyderabad”.",
                ok=False,
                executed=False,
                specialist=self.name,
                intent="job_search",
            )

        openings, errors = search_jobs(
            profile,
            location,
            remote,
            limit=5,
            searcher=self._searcher,
            fetcher=self._fetcher,
        )
        text = _format(profile, openings)
        if not openings and errors:
            text += f"\n(Search backend unavailable: {errors[0]})"
        sources = [opening.url for opening in openings if opening.url]
        return DelegatedResponse(
            text=text,
            ok=bool(openings),
            executed=False,
            specialist=self.name,
            intent="job_search",
            sources=sources,
            files=[],
        )

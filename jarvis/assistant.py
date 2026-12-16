"""The orchestrator: the "boss" layer over specialist agents.

Every request enters here first. The orchestrator keeps an ordered registry of
specialists and delegates to the first one that can handle the request:

1. system specialist — deterministic commands (volume, media, apps, timers,
   queries). Kept on the fast path; no model call.
2. Jyotisha specialist — astrology knowledge, live planetary positions,
   numerology, vaastu.
3. mythology specialist — deities, demons, epics, avatars and dharma themes.
4. gaming specialist — consoles, titles, channel data and video planning.
5. email specialist — read-only inbox listing and draft generation.
6. GitHub specialist — read-only repository health and activity.
7. health specialist — local metric summaries and general wellness context.
8. job-seeker specialist — searches public job boards, career pages and ATS
   feeds for openings matching a role, location or resume.
9. research specialist — web search, page fetching, summarization.

Future specialists (email, GitHub, messaging) slot into the same registry
without changing the routing logic. Anything unrecognized gets a clear
fallback instead of guessing.
"""

from __future__ import annotations

import re
import webbrowser

from . import audit as audit_module
from . import research
from .agent import LocalAgent
from .config import Config
from .delegation import DelegatedResponse
from .intent import parse
from .jyotisha import AstrologySpecialist
from .llm import chat as llm_chat, available as llm_available
from .mythology import MythologySpecialist
from .gaming import GamingSpecialist
from .email import EmailSpecialist
from .github import GitHubSpecialist
from .health import HealthSpecialist
from .jobs import JobSeekerSpecialist
from .tts import speak

RESEARCH_PATTERNS = (
    r"\bsearch\b",
    r"\bfind\b",
    r"\blook\s+up\b",
    r"\blatest\b",
    r"\bnews\b",
    r"\bcurrent\b",
    r"\bprice\b",
    r"\bweather\b",
    r"\bwho\s+is\b",
    r"\btell\s+me\s+about\b",
    r"\bopen\s+(?:the\s+)?(?:first|top|best)\b",
)


# --------------------------------------------------------------- system ----


class _SystemSpecialist:
    """Wraps the deterministic command core; unchanged behavior."""

    name = "system"

    def __init__(self, agent: LocalAgent):
        self.agent = agent

    def handles(self, text: str) -> bool:
        return parse(text).action != "unknown"

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        response = self.agent.respond(text, speak_output=False, assume_yes=assume_yes)
        return DelegatedResponse(
            text=response.text,
            ok=response.ok,
            executed=response.executed,
            specialist=self.name,
            intent=response.intent.action,
        )


# -------------------------------------------------------------- research ----


class ResearchSpecialist:
    """Searches the web, reads the most relevant pages, and answers."""

    name = "research"

    def __init__(self, config: Config | None = None, searcher=None, fetcher=None):
        self.config = config or Config()
        self._searcher = searcher or research.web_search
        self._fetcher = fetcher or research.fetch_page
        self.last_results: list[research.SearchResult] = []
        self.last_answer: str | None = None

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        if research.is_url(lowered):
            return True
        return any(re.search(pattern, lowered) for pattern in RESEARCH_PATTERNS)

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        question = (text or "").strip()
        try:
            if research.is_url(question):
                return self._answer_from_url(question.rstrip(".,;:)"))
            if re.search(r"\bopen\s+(?:the\s+)?(?:first|top|best)\b", question.lower()):
                return self._open_first_result()
            answer = self.research(question)
        except research.ResearchError as exc:
            return DelegatedResponse(
                f"Web research is unavailable: {exc}",
                False,
                False,
                self.name,
                "research",
            )
        except Exception as exc:  # network or parsing failures
            return DelegatedResponse(
                f"Research failed: {exc}",
                False,
                False,
                self.name,
                "research",
            )

        if answer.answer:
            return DelegatedResponse(
                text=answer.answer,
                ok=True,
                executed=True,
                specialist=self.name,
                intent="research",
                sources=answer.sources,
            )
        return DelegatedResponse(
            text="No results found for that search.",
            ok=False,
            executed=False,
            specialist=self.name,
            intent="research",
        )

    # ------------------------------------------------------------ internals --

    def research(self, question: str) -> research.ResearchAnswer:
        direct = research.direct_answer(question)
        if direct is not None:
            text, url = direct
            self.last_answer = text
            return research.ResearchAnswer(
                question,
                [research.SearchResult("Open-Meteo forecast", url, text.splitlines()[0][:200])],
                [],
                text,
                [url],
            )
        results = list(self._searcher(question, max_results=5))
        self.last_results = results
        if not results:
            return research.ResearchAnswer(question, [], [], None, [])
        pages: list[research.PageContent] = []
        for result in results[:2]:
            try:
                pages.append(self._fetcher(result.url))
            except Exception:
                continue
        answer = self._summarize(question, results, pages)
        sources = [result.url for result in results]
        if answer:
            self.last_answer = answer
            return research.ResearchAnswer(question, results, pages, answer, sources)
        return research.ResearchAnswer(question, results, pages, self._format(results, pages), sources)

    def _summarize(self, question: str, results, pages) -> str | None:
        if not llm_available():
            return None
        sources = []
        for index, result in enumerate(results, start=1):
            excerpt = ""
            for page in pages:
                if page.url == result.url:
                    excerpt = " ".join(page.text.split())[:800]
                    break
            sources.append(
                f"[{index}] {result.title} — {result.url}\n"
                f"{result.snippet}\n{excerpt}".strip()
            )
        prompt = (
            "Answer the user's question using only the sources below. Be concise, "
            "separate facts from uncertainty, and cite sources as [1], [2], etc. "
            "If the sources conflict or are insufficient, say so explicitly.\n\n"
            f"Question: {question}\n\n" + "\n\n".join(sources)
        )
        try:
            return llm_chat(
                system="You are a careful research assistant.",
                user=prompt,
                max_tokens=600,
            )
        except Exception:
            return None

    @staticmethod
    def _format(results, pages) -> str:
        lines = []
        for index, result in enumerate(results, start=1):
            lines.append(f"[{index}] {result.title}\n    {result.url}\n    {result.snippet}")
            for page in pages:
                if page.url == result.url:
                    excerpt = " ".join(page.text.split())[:300]
                    if excerpt:
                        lines.append(f"    → {excerpt}")
                    break
        return "\n".join(lines)

    def _answer_from_url(self, url: str) -> DelegatedResponse:
        page = self._fetcher(url)
        answer = self._summarize(url, [research.SearchResult(page.title, url, "")], [page])
        body = answer or page.text[:2000]
        return DelegatedResponse(
            text=f"{page.title}\n\n{body}",
            ok=True,
            executed=True,
            specialist=self.name,
            intent="research",
            sources=[url],
        )

    def _open_first_result(self) -> DelegatedResponse:
        if not self.last_results:
            return DelegatedResponse(
                "No search results open yet — search first, for example "
                "'search for the latest news on ...'.",
                False,
                False,
                self.name,
                "research",
            )
        url = self.last_results[0].url
        try:
            webbrowser.open(url)
        except Exception as exc:
            return DelegatedResponse(
                f"Could not open the browser: {exc}",
                False,
                False,
                self.name,
                "research",
            )
        return DelegatedResponse(
            text=f"Opened the top result: {url}",
            ok=True,
            executed=True,
            specialist=self.name,
            intent="research",
        )


# ------------------------------------------------------------ orchestrator ---


class Orchestrator:
    """Routes each request to the first specialist that can handle it."""

    def __init__(
        self,
        config: Config | None = None,
        audit: audit_module.AuditLog | None = None,
        searcher=None,
        fetcher=None,
    ):
        self.config = config or Config()
        self.audit = audit or audit_module.AuditLog(self.config.audit_path)
        self.system_agent = LocalAgent(self.config, self.audit)
        self.specialists = [
            _SystemSpecialist(self.system_agent),
            AstrologySpecialist(self.config),
            MythologySpecialist(self.config),
            GamingSpecialist(self.config),
            EmailSpecialist(self.config),
            GitHubSpecialist(self.config),
            HealthSpecialist(self.config),
            JobSeekerSpecialist(self.config, searcher=searcher, fetcher=fetcher),
            ResearchSpecialist(self.config, searcher=searcher, fetcher=fetcher),
        ]

    def handle(
        self,
        text: str,
        speak_output: bool = True,
        assume_yes: bool | None = None,
    ) -> DelegatedResponse:
        for specialist in self.specialists:
            if specialist.handles(text):
                response = specialist.execute(
                    text,
                    speak_output=speak_output,
                    assume_yes=bool(assume_yes),
                )
                self.audit.append(
                    event="delegated",
                    specialist=response.specialist,
                    input=text,
                    ok=response.ok,
                    executed=response.executed,
                    sources=response.sources,
                )
                if speak_output:
                    speak(response.spoken or response.text, enabled=True)
                return response

        greeting = self._greeting(text)
        if greeting is not None:
            if speak_output:
                speak(greeting, enabled=True)
            self.audit.append(event="greeting", input=text)
            return DelegatedResponse(
                text=greeting,
                ok=True,
                executed=False,
                specialist="jarvis",
                intent="greeting",
            )

        message = self._fallback_message()
        if speak_output:
            speak(message, enabled=True)
        self.audit.append(event="unhandled", input=text)
        return DelegatedResponse(
            text=message,
            ok=False,
            executed=False,
            specialist="none",
            intent="unknown",
        )

    @staticmethod
    def _greeting(text: str) -> str | None:
        lowered = (text or "").strip().lower().rstrip("!.,")
        greetings = {
            "hello": "Hello — I'm Jarvis, running locally on this machine.",
            "hi": "Hi. What would you like to do?",
            "hey": "Hey — what can I help with?",
            "good morning": "Good morning.",
            "good afternoon": "Good afternoon.",
            "good evening": "Good evening.",
        }
        return greetings.get(lowered)

    @staticmethod
    def _fallback_message() -> str:
        return (
            "I'm not sure how to do that yet. I can control the system (volume, "
            "media, apps, timers), search the web, check live weather, read "
            "planetary positions, look up consoles and games, list email "
            "(read-only), summarise GitHub repositories (read-only), and "
            "summarise health metrics from a local file. Try 'weather in "
            "Hyderabad' or 'volume up'."
        )

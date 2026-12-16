"""Read-only GitHub client and repository-health specialist.

Requires a token with read access (fine-grained or classic). Environment:

    JARVIS_GITHUB_TOKEN=ghp_...

The agent reports repository activity and health; it does not push, merge,
comment, or open issues. Those remain explicit human actions.
"""

from __future__ import annotations

import json
import re
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .config import Config
from .delegation import DelegatedResponse

API_BASE = "https://api.github.com"


def _mentions(text: str, token: str) -> bool:
    """True when `token` appears as a whole word (so "repo" does not match "report")."""
    pattern = r"(?<![a-z0-9])" + re.escape(token) + r"(?:s|es)?(?![a-z0-9])"
    return re.search(pattern, text) is not None
USER_AGENT = "JarvisLocal/0.1"


class GitHubError(RuntimeError):
    """Raised for missing tokens or API failures."""


@dataclass
class RepoSummary:
    full_name: str
    stars: int
    open_issues: int  # issues + pull requests, as reported by GitHub
    open_pull_requests: int | None = None
    default_branch: str = ""
    pushed_at: str = ""
    description: str = ""


@dataclass
class Issue:
    number: int
    title: str
    state: str
    created_at: str
    url: str


@dataclass
class WorkflowRun:
    name: str
    status: str
    conclusion: str
    url: str
    created_at: str


class GitHubClient:
    """Minimal read-only GitHub REST client."""

    def __init__(self, token: str | None = None, api_base: str = API_BASE):
        self.token = token or os.environ.get("JARVIS_GITHUB_TOKEN")
        self.api_base = api_base.rstrip("/")
        if not self.token:
            raise GitHubError("GitHub token not configured (set JARVIS_GITHUB_TOKEN).")

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        url = self.api_base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise GitHubError(f"GitHub API error {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise GitHubError(f"Network error: {exc.reason}") from exc

    def auth_user(self) -> str:
        payload = self._get("/user")
        return str(payload.get("login", "unknown"))

    def list_repos(self, per_page: int = 30, sort: str = "updated") -> list[RepoSummary]:
        payload = self._get(
            "/user/repos",
            {"per_page": per_page, "sort": sort, "affiliation": "owner,collaborator,organization_member"},
        )
        repos: list[RepoSummary] = []
        for item in payload if isinstance(payload, list) else []:
            repos.append(
                RepoSummary(
                    full_name=str(item.get("full_name", "")),
                    stars=int(item.get("stargazers_count", 0)),
                    open_issues=int(item.get("open_issues_count", 0)),
                    open_pull_requests=int(item.get("open_issues_count", 0)),
                    default_branch=str(item.get("default_branch", "")),
                    pushed_at=str(item.get("pushed_at", "")),
                    description=str(item.get("description") or ""),
                )
            )
        return repos

    def repo_summary(self, owner: str, repo: str) -> RepoSummary:
        payload = self._get(f"/repos/{owner}/{repo}")
        issues = self.open_issues(owner, repo, per_page=1)
        return RepoSummary(
            full_name=f"{owner}/{repo}",
            stars=int(payload.get("stargazers_count", 0)),
            open_issues=len(issues),
            open_pull_requests=None,
            default_branch=str(payload.get("default_branch", "")),
            pushed_at=str(payload.get("pushed_at", "")),
            description=str(payload.get("description") or ""),
        )

    def open_issues(self, owner: str, repo: str, state: str = "open", per_page: int = 10) -> list[Issue]:
        payload = self._get(
            f"/repos/{owner}/{repo}/issues",
            {"state": state, "per_page": per_page, "sort": "updated"},
        )
        issues: list[Issue] = []
        for item in payload if isinstance(payload, list) else []:
            if "pull_request" in item:
                continue
            issues.append(
                Issue(
                    number=int(item.get("number", 0)),
                    title=str(item.get("title", "")),
                    state=str(item.get("state", "")),
                    created_at=str(item.get("created_at", "")),
                    url=str(item.get("html_url", "")),
                )
            )
        return issues

    def recent_commits(self, owner: str, repo: str, per_page: int = 5) -> list[dict]:
        payload = self._get(
            f"/repos/{owner}/{repo}/commits",
            {"per_page": per_page},
        )
        commits = []
        for item in payload if isinstance(payload, list) else []:
            commit = item.get("commit", {})
            commits.append(
                {
                    "sha": str(item.get("sha", ""))[:7],
                    "message": str(commit.get("message", "")).splitlines()[0],
                    "date": str(commit.get("author", {}).get("date", "")),
                }
            )
        return commits

    def workflow_runs(self, owner: str, repo: str, per_page: int = 10) -> list[WorkflowRun]:
        payload = self._get(
            f"/repos/{owner}/{repo}/actions/runs",
            {"per_page": per_page},
        )
        runs: list[WorkflowRun] = []
        for item in (payload.get("workflow_runs", []) if isinstance(payload, dict) else []):
            runs.append(
                WorkflowRun(
                    name=str(item.get("name", "")),
                    status=str(item.get("status", "")),
                    conclusion=str(item.get("conclusion") or ""),
                    url=str(item.get("html_url", "")),
                    created_at=str(item.get("created_at", "")),
                )
            )
        return runs


class GitHubSpecialist:
    """Summarizes repository activity; read-only."""

    name = "github"

    def __init__(self, config: Config | None = None, client=None):
        self.config = config or Config()
        self._client = client

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        if any(_mentions(lowered, token) for token in (
            "github",
            "repo",
            "repository",
            "pull request",
            "commit",
            "ci",
            "workflow",
            "issue",
            "branch",
            "dependabot",
        )):
            return True
        # A bare "owner/repo" reference also targets this specialist; paths to
        # local files (e.g. /tmp/x.csv) do not count.
        for match in re.finditer(r"(?<![\w./\\-])[\w-]+/[\w-]+", lowered):
            token = match.group(0)
            if not token.lower().endswith((".csv", ".json", ".pdf", ".txt")):
                return True
        return False

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        lowered = (text or "").lower()
        try:
            client = self._client or GitHubClient()
        except GitHubError as exc:
            return DelegatedResponse(
                f"GitHub is not configured: {exc}",
                False,
                False,
                self.name,
                "github",
            )
        try:
            if self._asks_repo_health(lowered):
                return self._health_summary(client, text)
            repo = self._repo_from_text(text)
            if repo:
                owner, name = repo
                summary = client.repo_summary(owner, name)
                lines = [
                    f"{summary.full_name} — {summary.stars} stars",
                    f"Default branch: {summary.default_branch}",
                    f"Last push: {summary.pushed_at[:10]}",
                ]
                if summary.description:
                    lines.append(summary.description)
                return DelegatedResponse("\n".join(lines), True, False, self.name, "repo")
            return DelegatedResponse(
                "Tell me what to check — repository health, open issues, recent "
                "commits, or workflow failures — and optionally a repo like "
                "'owner/repo'.",
                True,
                False,
                self.name,
                "github",
            )
        except GitHubError as exc:
            return DelegatedResponse(
                f"GitHub query failed: {exc}",
                False,
                False,
                self.name,
                "github",
            )

    def _asks_repo_health(self, lowered: str) -> bool:
        return any(
            token in lowered
            for token in ("health", "status", "failing", "broken", "overdue", "repos", "summary")
        )

    def _health_summary(self, client, text: str) -> DelegatedResponse:
        repos = client.list_repos(per_page=15)
        if not repos:
            return DelegatedResponse("No repositories found for this account.", True, False, self.name, "github")
        lines = [f"{len(repos)} most recently updated repositories:"]
        for repo in repos:
            flag = " ⚠" if repo.open_issues > 25 else ""
            lines.append(
                f"• {repo.full_name} — {repo.stars}★, {repo.open_issues} open items{flag}, "
                f"pushed {repo.pushed_at[:10]}"
            )
        return DelegatedResponse("\n".join(lines), True, False, self.name, "github")

    @staticmethod
    def _repo_from_text(text: str) -> tuple[str, str] | None:
        for token in text.replace("\\", "/").split():
            cleaned = token.strip("`'\"()[],")
            if "/" in cleaned:
                parts = cleaned.split("/")
                if len(parts) >= 2 and all(parts[:2]):
                    return parts[0], parts[1]
        return None

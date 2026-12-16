"""GitHub specialist tests (injected fake client; no API calls)."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from jarvis.github import GitHubSpecialist, RepoSummary


class FakeGitHub:
    def list_repos(self, per_page=30, sort="updated"):
        return [
            RepoSummary(
                full_name="owner/active-project",
                stars=120,
                open_issues=3,
                default_branch="main",
                pushed_at="2026-12-10T09:00:00Z",
            ),
            RepoSummary(
                full_name="owner/quiet-project",
                stars=8,
                open_issues=40,
                default_branch="main",
                pushed_at="2025-01-01T00:00:00Z",
            ),
        ]

    def repo_summary(self, owner, repo):
        return RepoSummary(
            full_name=f"{owner}/{repo}",
            stars=42,
            open_issues=2,
            default_branch="main",
            pushed_at="2026-11-30T12:00:00Z",
            description="A sample project.",
        )

    def open_issues(self, owner, repo, state="open", per_page=10):
        return []


class GitHubSpecialistTests(unittest.TestCase):
    def test_routing(self) -> None:
        specialist = GitHubSpecialist()
        self.assertTrue(specialist.handles("repo health"))
        self.assertTrue(specialist.handles("any failing workflows"))
        self.assertFalse(specialist.handles("what's the weather"))

    def test_health_summary(self) -> None:
        specialist = GitHubSpecialist(client=FakeGitHub())
        response = specialist.execute("how are my repos doing", speak_output=False)
        self.assertIn("active-project", response.text)
        self.assertIn("open items", response.text)

    def test_specific_repo(self) -> None:
        specialist = GitHubSpecialist(client=FakeGitHub())
        response = specialist.execute("show owner/sample", speak_output=False)
        self.assertIn("owner/sample", response.text)
        self.assertIn("42", response.text)

    def test_missing_token(self) -> None:
        with mock.patch.dict("os.environ", {"JARVIS_GITHUB_TOKEN": ""}):
            specialist = GitHubSpecialist()
            response = specialist.execute("repo health", speak_output=False)
        self.assertIn("not configured", response.text)


if __name__ == "__main__":
    unittest.main()

"""Tests for the job-search specialist."""

from __future__ import annotations

import unittest

from jarvis.jobs import JobSeekerSpecialist, _jsonld_jobs, _resume_terms, search_jobs
from jarvis.research import PageContent, SearchResult

JSONLD_PAGE = """
<html><body>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "Senior Python Engineer",
  "hiringOrganization": {"@type": "Organization", "name": "Acme Systems"},
  "jobLocation": {"@type": "PostalAddress", "addressLocality": "Hyderabad", "addressRegion": "Telangana"},
  "datePosted": "2026-12-01",
  "url": "https://boards.greenhouse.io/acme/jobs/123",
  "description": "Build REST APIs and mentor engineers."
}
</script></body></html>
"""


class FakeSearcher:
    def __init__(self, results=None, error=None):
        self.results = results or []
        self.error = error
        self.queries = []

    def __call__(self, query, max_results=5):
        self.queries.append(query)
        if self.error:
            raise RuntimeError(self.error)
        return self.results[:max_results]


class FakeFetcher:
    def __init__(self, text=JSONLD_PAGE, title="Senior Python Engineer"):
        self.text = text
        self.title = title
        self.urls = []

    def __call__(self, url, max_chars=6000):
        self.urls.append(url)
        return PageContent(url=url, title=self.title, text=self.text)


class JobSeekerTests(unittest.TestCase):
    def test_handles_job_queries(self):
        specialist = JobSeekerSpecialist()
        assert specialist.handles("find senior python jobs in Hyderabad")
        assert specialist.handles("any remote openings for data engineers?")
        assert specialist.handles("what vacancies are there near me")
        assert specialist.handles("apply for a backend role")

    def test_does_not_hijack_other_requests(self):
        specialist = JobSeekerSpecialist()
        assert not specialist.handles("volume up")
        assert not specialist.handles("what's the weather in Hyderabad")
        assert not specialist.handles("resume")  # media resume, not a job search
        assert not specialist.handles("open the browser")

    def test_search_parses_structured_job_postings(self):
        searcher = FakeSearcher(
            [SearchResult("Senior Python Engineer", "https://boards.greenhouse.io/acme/jobs/123", "Build APIs")]
        )
        fetcher = FakeFetcher()
        openings, errors = search_jobs(
            "python", location="Hyderabad", searcher=searcher, fetcher=fetcher
        )
        assert not errors
        assert len(openings) == 1
        opening = openings[0]
        assert opening.title == "Senior Python Engineer"
        assert opening.company == "Acme Systems"
        assert opening.location == "Hyderabad, Telangana"
        assert opening.posted == "2026-12-01"
        assert opening.url.endswith("/jobs/123")
        assert fetcher.urls == ["https://boards.greenhouse.io/acme/jobs/123"]

    def test_jsonld_extraction_handles_multiple_postings(self):
        page = JSONLD_PAGE + JSONLD_PAGE.replace("123", "456")
        payloads = _jsonld_jobs(page)
        assert len(payloads) == 2
        assert all(payload.get("@type") == "JobPosting" for payload in payloads)

    def test_duplicate_urls_are_collapsed(self):
        url = "https://boards.greenhouse.io/acme/jobs/123"
        searcher = FakeSearcher(
            [
                SearchResult("Senior Python Engineer", url, "Build APIs"),
                SearchResult("Senior Python Engineer — Acme", url, "Build APIs"),
            ]
        )
        openings, _ = search_jobs("python", searcher=searcher, fetcher=FakeFetcher())
        assert len(openings) == 1

    def test_search_results_without_structured_data_still_count(self):
        url = "https://www.linkedin.com/jobs/view/999/"
        searcher = FakeSearcher([SearchResult("Backend Engineer", url, "Remote-first team")])
        fetcher = FakeFetcher(text="<html><body>No schema here</body></html>", title="Backend Engineer")
        openings, _ = search_jobs("backend", searcher=searcher, fetcher=fetcher)
        assert openings and openings[0].title == "Backend Engineer"
        assert openings[0].url == url

    def test_no_results_message(self):
        specialist = JobSeekerSpecialist()
        response = JobSeekerSpecialist(searcher=FakeSearcher([]), fetcher=FakeFetcher()).execute(
            "find quantum welding jobs"
        )
        assert response.ok is False
        assert response.intent == "job_search"
        assert "No openings surfaced" in response.text

    def test_empty_profile_asks_for_clarification(self):
        specialist = JobSeekerSpecialist()
        response = specialist.execute("jobs")
        assert response.ok is False
        assert "What role" in response.text

    def test_resume_terms_are_extracted(self, tmp_path=None):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            resume = Path(folder) / "resume.txt"
            resume.write_text(
                "Python developer with Django, REST APIs, PostgreSQL and testing. "
                "Django REST APIs and PostgreSQL again.",
                encoding="utf-8",
            )
            terms = _resume_terms(str(resume))
            assert "django" in terms or "python" in terms
            assert _resume_terms(str(Path(folder) / "missing.txt")) == []

    def test_remote_flag_and_location_are_parsed(self):
        searcher = FakeSearcher(
            [SearchResult("ML Engineer", "https://boards.greenhouse.io/ml/jobs/7", "Remote")]
        )
        openings, _ = search_jobs(
            "machine learning engineer",
            location="Remote",
            remote=True,
            searcher=searcher,
            fetcher=FakeFetcher(),
        )
        assert openings
        assert any("remote" in query.lower() for query in searcher.queries)

    def test_specialist_returns_sources(self):
        url = "https://boards.greenhouse.io/acme/jobs/123"
        searcher = FakeSearcher([SearchResult("Engineer", url, "Build APIs")])
        response = JobSeekerSpecialist(searcher=searcher, fetcher=FakeFetcher()).execute(
            "find python developer jobs"
        )
        assert response.ok is True
        assert response.sources == [url]
        assert response.specialist == "jobs"


if __name__ == "__main__":
    unittest.main()
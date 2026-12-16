"""Email specialist tests (injected fake client; no IMAP)."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from jarvis.email import EmailMessage, EmailSpecialist


class FakeEmailClient:
    def __init__(self, messages=None):
        self.messages = messages or []
        self.queries = []
        self.sent = False

    def list_messages(self, query="ALL", max_results=20):
        self.queries.append(query)
        return self.messages[:max_results]

    def send(self, **kwargs):
        self.sent = True


MESSAGES = [
    EmailMessage("1", "Coach <coach@example.com>", "Session plan", "Mon, 01 Dec 2026", "See attached plan."),
]


class EmailSpecialistTests(unittest.TestCase):
    def test_routing(self) -> None:
        specialist = EmailSpecialist()
        self.assertTrue(specialist.handles("show my unread email"))
        self.assertTrue(specialist.handles("inbox"))
        self.assertFalse(specialist.handles("what's the weather"))

    def test_list_messages(self) -> None:
        client = FakeEmailClient(MESSAGES)
        specialist = EmailSpecialist(client=client)
        response = specialist.execute("show inbox", speak_output=False)
        self.assertIn("Session plan", response.text)
        self.assertEqual(client.queries, ["ALL"])

    def test_unread_query(self) -> None:
        client = FakeEmailClient(MESSAGES)
        specialist = EmailSpecialist(client=client)
        specialist.execute("unread email", speak_output=False)
        self.assertEqual(client.queries, ["UNSEEN"])

    def test_draft_never_sends(self) -> None:
        client = FakeEmailClient(MESSAGES)
        specialist = EmailSpecialist(client=client)
        response = specialist.execute("draft a reply to the last message", speak_output=False)
        self.assertIn("Draft only", response.text)
        self.assertFalse(client.sent)

    def test_missing_credentials(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"JARVIS_EMAIL_HOST": "", "JARVIS_EMAIL_USER": "", "JARVIS_EMAIL_PASSWORD": ""},
        ):
            specialist = EmailSpecialist()
            response = specialist.execute("show inbox", speak_output=False)
        self.assertIn("not configured", response.text)


if __name__ == "__main__":
    unittest.main()

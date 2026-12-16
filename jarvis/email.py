"""Read-only email access plus a draft-only assistant.

Credentials come from the environment (or constructor arguments) and are never
written to config files:

    JARVIS_EMAIL_HOST=imap.gmail.com
    JARVIS_EMAIL_USER=you@example.com
    JARVIS_EMAIL_PASSWORD=app-password

Only IMAP is implemented. Sending is intentionally absent: this agent can list,
summarize and draft, but delivery stays a manual, explicit step.
"""

from __future__ import annotations

import email as email_lib
import imaplib
import os
import re
from dataclasses import dataclass

from .config import Config
from .delegation import DelegatedResponse
from .llm import available as llm_available
from .llm import chat as llm_chat


class EmailError(RuntimeError):
    """Raised for missing credentials or IMAP failures."""


@dataclass
class EmailMessage:
    uid: str
    sender: str
    subject: str
    date: str
    snippet: str


def _decode_header(value: str) -> str:
    try:
        parts = email_lib.header.decode_header(value)
        return "".join(
            part.decode(encoding or "utf-8", errors="replace") if isinstance(part, bytes) else part
            for part in parts
        )
    except Exception:
        return str(value)


def _extract_snippet(message) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                try:
                    return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="replace")[:300]
                except Exception:
                    continue
        return ""
    try:
        payload = message.get_payload(decode=True)
        return payload.decode(message.get_content_charset() or "utf-8", errors="replace")[:300]
    except Exception:
        return ""


class EmailClient:
    """Minimal IMAP client; read-only by design."""

    def __init__(self, host: str | None = None, username: str | None = None, password: str | None = None, port: int = 993):
        self.host = host or os.environ.get("JARVIS_EMAIL_HOST")
        self.username = username or os.environ.get("JARVIS_EMAIL_USER")
        self.password = password or os.environ.get("JARVIS_EMAIL_PASSWORD")
        self.port = port
        missing = [
            name
            for name, value in (("host", self.host), ("username", self.username), ("password", self.password))
            if not value
        ]
        if missing:
            raise EmailError(
                "Email credentials missing: " + ", ".join(missing) + ". Set JARVIS_EMAIL_HOST/USER/PASSWORD."
            )

    def list_messages(self, query: str = "ALL", max_results: int = 20) -> list[EmailMessage]:
        connection = imaplib.IMAP4_SSL(self.host, self.port)
        try:
            connection.login(self.username, self.password)
            connection.select("INBOX")
            status, data = connection.search(None, query)
            if status != "OK":
                raise EmailError("IMAP search failed.")
            uids = data[0].split()
            selected = uids[-max_results:]
            messages: list[EmailMessage] = []
            for uid in reversed(selected):
                status, payload = connection.fetch(uid, "(RFC822)")
                if status != "OK" or not payload or not isinstance(payload[0], tuple):
                    continue
                raw = payload[0][1]
                message = email_lib.message_from_bytes(raw)
                messages.append(
                    EmailMessage(
                        uid=uid.decode(),
                        sender=str(message.get("From", "")),
                        subject=_decode_header(str(message.get("Subject", ""))),
                        date=str(message.get("Date", "")),
                        snippet=" ".join(_extract_snippet(message).split()),
                    )
                )
            return messages
        finally:
            try:
                connection.logout()
            except Exception:
                pass


class EmailSpecialist:
    """Lists, filters and drafts; never sends."""

    name = "email"

    def __init__(self, config: Config | None = None, client=None):
        self.config = config or Config()
        self._client = client

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        return any(
            token in lowered
            for token in ("email", "inbox", "unread", "mail", "gmail", "outlook", "message")
        )

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        lowered = (text or "").lower()
        try:
            client = self._client or EmailClient()
        except EmailError as exc:
            return DelegatedResponse(
                f"Email is not configured: {exc}",
                False,
                False,
                self.name,
                "email",
            )

        try:
            if "draft" in lowered:
                return self._draft_response(text, client)
            query = self._query_for(lowered)
            messages = client.list_messages(query, max_results=10)
            if not messages:
                return DelegatedResponse(
                    "No matching messages in the inbox.",
                    True,
                    False,
                    self.name,
                    "email",
                )
            lines = [f"{len(messages)} message(s) in INBOX:"]
            for message in messages:
                lines.append(f"• [{message.date[:16]}] {message.subject}")
                lines.append(f"  From: {message.sender}")
                if message.snippet:
                    lines.append(f"  {message.snippet[:180]}")
            return DelegatedResponse("\n".join(lines), True, False, self.name, "email")
        except Exception as exc:
            return DelegatedResponse(
                f"Could not read the inbox: {exc}",
                False,
                False,
                self.name,
                "email",
            )

    # ------------------------------------------------------------- internals ---

    def _query_for(self, lowered: str) -> str:
        if "unread" in lowered:
            return "UNSEEN"
        if "starred" in lowered:
            return "FLAGGED"
        return "ALL"

    def _draft_response(self, text: str, client: EmailClient) -> DelegatedResponse:
        recipients = []
        match = re.search(r"(?:to|reply to)\s+([^\s,;]+)", text, re.IGNORECASE)
        if match:
            recipients.append(match.group(1))
        messages = client.list_messages("ALL", max_results=3)
        subject = "Re: " + messages[0].subject if messages else "Draft"
        prompt = (
            "Write a short, polite email reply. Return only the email body, "
            "no subject line and no greeting placeholder beyond 'Hello'."
        )
        body = None
        if llm_available():
            body = llm_chat(system="You write concise professional emails.", user=prompt, max_tokens=250)
        if body is None:
            body = (
                "Thanks for your message. I've reviewed it and will follow up shortly.\n\n"
                "Best regards"
            )
        recipient = recipients[0] if recipients else "(recipient not specified)"
        lines = [
            "Draft only — nothing has been sent.",
            f"To: {recipient}",
            f"Subject: {subject}",
            "",
            body,
        ]
        return DelegatedResponse("\n".join(lines), True, False, self.name, "draft")

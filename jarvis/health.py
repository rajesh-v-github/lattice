"""Health and wellness specialist.

This is a local data assistant, not a clinician. It can summarize metrics you
record (steps, sleep, workouts, weight) and answer general wellness questions
from a small curated set of principles. It never diagnoses, prescribes, or
replaces professional care; anything involving symptoms, medication, or
injury is explicitly escalated to a qualified professional.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import Config
from .delegation import DelegatedResponse
from .pdf import PdfReport

WELLNESS_NOTES = {
    "sleep": (
        "Most adults need roughly 7–9 hours; consistency of schedule matters as "
        "much as total time. Persistent insomnia or daytime impairment is worth "
        "discussing with a clinician."
    ),
    "activity": (
        "Regular movement supports cardiovascular health and mood; build "
        "gradually and include recovery days. Sudden intense training after "
        "inactivity carries injury risk."
    ),
    "recovery": (
        "Rest days, sleep and nutrition are part of training, not absences from "
        "it. Persistent pain or fatigue is a signal to reduce load and seek advice."
    ),
    "weight": (
        "Weight fluctuates naturally with fluid, food and training cycles; trends "
        "over weeks matter more than single readings. Avoid extreme or rapid "
        "changes without professional guidance."
    ),
}

DISCLAIMER = (
    "This is general wellness information, not medical advice. For symptoms, "
    "injuries, medication questions, or persistent changes, consult a qualified "
    "health professional."
)


@dataclass
class MetricSummary:
    metric: str
    count: int
    latest: float | None
    average: float | None
    minimum: float | None
    maximum: float | None
    change: float | None


class HealthData:
    """Loads simple local metric files (CSV or JSON)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"No health data file at {self.path}")

    def rows(self) -> list[dict]:
        return self._rows()

    def _rows(self) -> list[dict]:
        if self.path.suffix.lower() == ".json":
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                return payload.get("entries", [])
            return payload
        with self.path.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))

    def summarize(self) -> list[MetricSummary]:
        rows = self._rows()
        metrics: dict[str, list[float]] = {}
        for row in rows:
            metric = str(row.get("metric") or row.get("name") or "").strip()
            raw = row.get("value")
            if metric and raw not in (None, ""):
                try:
                    metrics.setdefault(metric, []).append(float(raw))
                except ValueError:
                    continue
        summaries = []
        for metric, values in sorted(metrics.items()):
            summaries.append(
                MetricSummary(
                    metric=metric,
                    count=len(values),
                    latest=values[-1],
                    average=round(sum(values) / len(values), 2),
                    minimum=min(values),
                    maximum=max(values),
                    change=round(values[-1] - values[0], 2),
                )
            )
        return summaries


class HealthSpecialist:
    """Summarizes local metrics; gives general wellness context only."""

    name = "health"

    def __init__(self, config: Config | None = None):
        self.config = config or Config()

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        return any(
            token in lowered
            for token in (
                "health",
                "sleep",
                "steps",
                "workout",
                "workouts",
                "recovery",
                "weight",
                "wellness",
                "heart rate",
                "training log",
            )
        )

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        lowered = (text or "").lower()
        path = self._extract_path(text)
        if path:
            try:
                summaries = HealthData(path).summarize()
            except FileNotFoundError as exc:
                return DelegatedResponse(str(exc), False, False, self.name, "health")
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                return DelegatedResponse(f"Could not read that file: {exc}", False, False, self.name, "health")
            if not summaries:
                return DelegatedResponse("No numeric metrics found in that file.", True, False, self.name, "health")
            lines = [f"Metrics from {Path(path).name}:"]
            for summary in summaries:
                lines.append(
                    f"• {summary.metric}: latest {summary.latest:g}, average {summary.average:g}, "
                    f"range {summary.minimum:g}–{summary.maximum:g} (n={summary.count}, change {summary.change:+.2f})"
                )
            lines.append("")
            lines.append(DISCLAIMER)

            wants_pdf = any(token in lowered for token in ("pdf", "report", "document"))
            if wants_pdf:
                out_path = self._extract_output(text)
                days = self._days_window(lowered)
                try:
                    saved = build_health_report(path, out_path, days=days)
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    return DelegatedResponse(
                        f"Could not write the PDF report: {exc}",
                        False,
                        False,
                        self.name,
                        "health",
                    )
                lines.append("")
                lines.append(f"PDF report written to: {saved}")
                spoken = self._spoken_summary(summaries) + f" A PDF report was saved to {saved}."
                return DelegatedResponse("\n".join(lines), True, False, self.name, "health",
                                         files=[str(saved)], spoken=spoken)

            spoken = self._spoken_summary(summaries)
            return DelegatedResponse("\n".join(lines), True, False, self.name, "health", spoken=spoken)

        if any(token in lowered for token in ("pdf", "report", "document")):
            return DelegatedResponse(
                "Give me the file to summarise — for example "
                '"summarise my sleep in ~/health/sleep.csv and make a PDF" — '
                "and I will write both the summary and the report.\n\n" + DISCLAIMER,
                True,
                False,
                self.name,
                "health",
            )
        for keyword, note in WELLNESS_NOTES.items():
            if keyword in lowered:
                return DelegatedResponse(f"{note}\n\n{DISCLAIMER}", True, False, self.name, "health")
        return DelegatedResponse(
            "Tell me a metric to summarize (with a path to a CSV/JSON file), or ask "
            "about sleep, activity, recovery or weight. I can offer general "
            "wellness context, not diagnosis.\n\n" + DISCLAIMER,
            True,
            False,
            self.name,
            "health",
        )

    @staticmethod
    def _extract_output(text: str) -> str | None:
        for token in text.replace("\\", " ").split():
            cleaned = token.strip("\"'()[],")
            if cleaned.lower().endswith(".pdf"):
                return cleaned
        return None

    @staticmethod
    def _days_window(lowered: str) -> int | None:
        for token, window in (("last 7 days", 7), ("last 14 days", 14), ("last 30 days", 30), ("last 90 days", 90)):
            if token in lowered:
                return window
        return None

    @staticmethod
    def _spoken_summary(summaries) -> str:
        parts = []
        for summary in summaries[:3]:
            parts.append(
                f"{summary.metric} averaged {summary.average:g} over {summary.count} readings, "
                f"latest {summary.latest:g}"
            )
        return "Here's the picture: " + "; ".join(parts) + "."

    @staticmethod
    def _extract_path(text: str) -> str | None:
        for token in text.replace("\\", " ").split():
            cleaned = token.strip("\"'()[],")
            if cleaned.lower().endswith((".csv", ".json")):
                return cleaned
            if "/" in cleaned and Path(cleaned).exists():
                return cleaned
        return None


# --------------------------------------------------------------- PDF reports ---

GUIDANCE = (
    (("sleep", "rest", "nap"), WELLNESS_NOTES["sleep"]),
    (("step", "distance", "activity", "run", "walk", "workout", "training", "session"), WELLNESS_NOTES["activity"]),
    (("recovery", "rest day", "resting"), WELLNESS_NOTES["recovery"]),
    (("weight", "mass", "body fat"), WELLNESS_NOTES["weight"]),
)


def _guidance_for(metric: str) -> str | None:
    lowered = metric.lower()
    for keywords, note in GUIDANCE:
        if any(keyword in lowered for keyword in keywords):
            return note
    return None


def _parse_day(value) -> date | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%b %d, %Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _row_day(row: dict) -> date | None:
    for key in ("date", "day", "timestamp", "when"):
        if key in row:
            parsed = _parse_day(row[key])
            if parsed:
                return parsed
    return None


def build_health_report(
    data_path: str | Path,
    out_path: str | Path | None = None,
    *,
    title: str = "Health summary",
    days: int | None = None,
) -> Path:
    """Render a PDF report from a CSV/JSON metric file."""
    data_path = Path(data_path)
    if out_path is None:
        stamp = date.today().isoformat()
        out_path = data_path.parent / f"health-report-{stamp}.pdf"
    out_path = Path(out_path)

    rows = HealthData(data_path).rows()
    if days:
        cutoff = date.today() - timedelta(days=days)
        filtered = []
        for row in rows:
            day = _row_day(row)
            if day is None or day >= cutoff:
                filtered.append(row)
        rows = filtered

    report = PdfReport(title=title, subtitle=f"Generated {date.today().isoformat()} · source: {data_path.name}")
    summaries = HealthData(data_path).summarize()

    report.h1("Overview")
    metric_count = len(summaries)
    if rows:
        days_seen = sorted({d for d in (_row_day(r) for r in rows) if d})
        span = ""
        if days_seen:
            span = f" from {days_seen[0].isoformat()} to {days_seen[-1].isoformat()}"
        report.p(
            f"{metric_count} metric(s) across {len(rows)} reading(s){span}. "
            "Trends below are descriptive; single readings are noisy and should not be "
            "read as verdicts."
        )
    else:
        report.p("No readings were found in the supplied file.")

    for summary in summaries:
        report.h2(summary.metric.capitalize())
        report.kv(
            [
                ("Readings", f"{summary.count}"),
                ("Latest", f"{summary.latest:g}"),
                ("Average", f"{summary.average:g}"),
                ("Range", f"{summary.minimum:g} – {summary.maximum:g}"),
                ("Change", f"{summary.change:+.2f} (first to last)"),
            ]
        )
        guidance = _guidance_for(summary.metric)
        if guidance:
            report.p(guidance, size=10, leading=14, color=(0.18, 0.18, 0.18))
        report.spacer(6)

    if rows and len(rows) <= 120:
        report.h1("Reading detail")
        headers = ["Date", "Metric", "Value"]
        detail_rows = []
        for row in rows:
            day = _row_day(row)
            metric = str(row.get("metric") or row.get("name") or "").strip()
            raw = row.get("value")
            detail_rows.append([day.isoformat() if day else "—", metric, str(raw) if raw is not None else "—"])
        report.table(headers, detail_rows, widths=[1.0, 1.2, 0.8], align_right={2}, font_size=8.5)

    report.h1("Notes")
    report.p(
        "This report summarises the numbers you supplied; it does not interpret them "
        "medically and cannot detect anything by itself. Compare trends over time rather "
        "than single readings, and treat sudden or unexplained changes as a reason to "
        "consult a qualified professional."
    )
    report.note(DISCLAIMER)

    saved = report.save(out_path)
    return saved

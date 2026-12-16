"""Content-planning helpers for video production.

The planner produces structured outlines and templates. It does not fabricate
frame data or matchup verdicts: character-specific numbers change between
titles and patches, so the generated guides deliberately mark where verified
in-game or community data should be inserted.
"""

from __future__ import annotations

from dataclasses import dataclass, field

CHARACTERS = {
    "leo": {
        "name": "Leo",
        "aliases": ["leo", "leo k", "kleisen", "leo kleisen"],
        "series": "Tekken",
        "notes": (
            "The character you referred to as 'Leo Kleisen' is treated here as "
            "Leo, the Tekken fighter; if 'Kleisen' refers to a different name, "
            "tell the agent and it will adjust the profile."
        ),
        "guide_topics": [
            "neutral game: spacing, pokes, and whiff punishment",
            "defense: blocking, sidestepping, and counter options",
            "offense: safe pressure strings and mix-ups",
            "punish situations and okizeme (wake-up pressure)",
            "adaptation: reading opponent habits mid-match",
        ],
    },
}


@dataclass
class VideoPlan:
    position: int
    title: str
    goal: str
    sections: list[str] = field(default_factory=list)


def find_character(name: str) -> tuple[str, dict] | None:
    lowered = (name or "").lower()
    for key, entry in CHARACTERS.items():
        for alias in entry["aliases"]:
            if alias in lowered:
                return key, entry
    return None


def build_character_series(character: str, mode: str = "Ranked") -> list[VideoPlan]:
    """Return a multi-video guide plan for one character."""
    found = find_character(character)
    if not found:
        return []
    _, entry = found
    label = f"{entry['name']} ({entry['series']})"
    return [
        VideoPlan(
            1,
            f"{label} Fundamentals — Neutral and Footwork",
            "Establish the character's spacing and movement vocabulary.",
            [
                "Show 2–3 core neutral positions with your recorded clips.",
                "Explain the read: what the opponent is likely attempting.",
                "Demo one repeatable drill viewers can practise offline.",
            ],
        ),
        VideoPlan(
            2,
            f"{label} Defense — Blocking, Sidesteps and Counters",
            "Make defense feel concrete rather than abstract.",
            [
                "Contrast passive blocking with reactive options.",
                "Show one or two punishable opponent habits.",
                "Point out common defensive mistakes to avoid.",
            ],
        ),
        VideoPlan(
            3,
            f"{label} Matchup Guide — Strengths and Risks",
            "Provide a matchup framework viewers can apply to any opponent.",
            [
                "Present a matrix: opponent, your advantage, their risk, key tactic.",
                "Walk through one matchup in full using footage.",
                "Note that matchup details shift with patches; verify in-game.",
            ],
        ),
        VideoPlan(
            4,
            f"Climbing to {mode} — Mindset and Adaptation",
            "Connect mechanics to the mental side of ranked play.",
            [
                "Explain how to review losses without tilting.",
                "Show a decision point where a safer option changed the round.",
                "Outline a simple session routine: warm-up, review, stop rule.",
            ],
        ),
        VideoPlan(
            5,
            f"{label} Advanced Drills — Turning Habits into Instincts",
            "Give viewers a practice plan they can follow for a week.",
            [
                "List three drills with clear success criteria.",
                "Show the drill performed, then a common failure mode.",
                "Invite viewers to share results for a follow-up video.",
            ],
        ),
    ]


def build_matchup_matrix(opponents: list[str] | None = None) -> str:
    """Return a fillable matchup table template."""
    rows = opponents or ["(opponent 1)", "(opponent 2)", "(opponent 3)"]
    lines = [
        "| Opponent | Your advantage | Their risk | Key tactic |",
        "|---|---|---|---|",
    ]
    for opponent in rows:
        lines.append(f"| {opponent} |  |  |  |")
    lines.append("")
    lines.append(
        "Fill each row from your own matches or verified community resources; "
        "patch changes can shift matchup details."
    )
    return "\n".join(lines)


def suggest_series_metadata(character: str, mode: str = "Ranked") -> dict:
    """Return title/tag suggestions for a guide series."""
    found = find_character(character)
    name = found[1]["name"] if found else character
    return {
        "titles": [
            f"{name} {mode} Guide — Fundamentals",
            f"{name} {mode} Guide — Defense and Punishes",
            f"{name} {mode} Guide — Matchup Playbook",
            f"How to Climb to {mode} with {name}",
        ],
        "tags": [name, "Tekken 8", mode, "guide", "character guide", "tips"],
        "description_hint": (
            "Practical, clip-driven guide using recorded matches; state the patch "
            "version and that matchup details can shift with balance changes."
        ),
    }

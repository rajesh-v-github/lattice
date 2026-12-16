"""Mythology specialist: devas, asuras, avatars, epics and dharma themes.

The content here is deliberately concise and summary-level. The Mahabharata,
Ramayana, Puranas and related texts survive in many recensions and regional
versions; details (names, episode order, emphases) differ across traditions.
Answers therefore present widely shared outlines and flag variation rather than
asserting a single canonical version. The texts themselves are ancient and
public-domain; these entries are original summaries, not quotations from any
particular translation.
"""

from __future__ import annotations

import re

from .config import Config
from .delegation import DelegatedResponse

TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

DEVATAS = {
    "Brahma": {
        "sanskrit": "Brahma",
        "telugu": "బ్రహ్మ",
        "summary": (
            "The creator in the Trimurti, associated with the Vedas and knowledge; "
            "often depicted with four heads. Worship of Brahma is relatively rare "
            "compared with Vishnu and Shiva."
        ),
        "aliases": ["brahma", "creator"],
    },
    "Vishnu": {
        "sanskrit": "Vishnu",
        "telugu": "విష్ణువు",
        "summary": (
            "The preserver in the Trimurti, who sustains cosmic order and descends "
            "in avatars when the world needs protection. Associated with the serpent "
            "Shesha and goddess Lakshmi; his abode is Vaikuntha."
        ),
        "aliases": ["vishnu", "hari", "narayana", "preserver"],
    },
    "Shiva": {
        "sanskrit": "Shiva",
        "telugu": "శివుడు",
        "summary": (
            "The transformer in the Trimurti — destroyer of ignorance and evil, and "
            "source of renewal. The great ascetic and householder, consort of Parvati, "
            "worshipped as the linga; associated with the Ganga's descent to earth."
        ),
        "aliases": ["shiva", "mahesh", "maheshvara", "destroyer", "shankara"],
    },
    "Saraswati": {
        "sanskrit": "Saraswati",
        "telugu": "సరస్వతి",
        "summary": "Goddess of learning, speech, music and the arts; consort of Brahma.",
        "aliases": ["saraswati", "sarasvati"],
    },
    "Lakshmi": {
        "sanskrit": "Lakshmi",
        "telugu": "లక్ష్మీ",
        "summary": "Goddess of prosperity, fortune and auspiciousness; consort of Vishnu.",
        "aliases": ["lakshmi", "shri"],
    },
    "Parvati": {
        "sanskrit": "Parvati",
        "telugu": "పార్వతి",
        "summary": (
            "Goddess of power, love and devotion; consort of Shiva and mother of "
            "Ganesha and Kartikeya. Her fierce forms include Durga and Kali."
        ),
        "aliases": ["parvati", "girija"],
    },
    "Ganesha": {
        "sanskrit": "Ganesha",
        "telugu": "గణేశు",
        "summary": (
            "The elephant-headed god of beginnings, wisdom and the removal of "
            "obstacles; traditionally invoked before undertakings. Son of Shiva and Parvati."
        ),
        "aliases": ["ganesha", "ganapati", "vinayaka"],
    },
    "Hanuman": {
        "sanskrit": "Hanuman",
        "telugu": "హనుమాం",
        "summary": (
            "The devoted servant of Rama in the Ramayana, famed for strength, courage "
            "and unwavering loyalty; a central figure in the Sundara Kanda."
        ),
        "aliases": ["hanuman", "anjaneya"],
    },
    "Kartikeya": {
        "sanskrit": "Kartikeya",
        "telugu": "కార్తీకేయ",
        "summary": "Commander of the divine armies; son of Shiva and Parvati.",
        "aliases": ["kartikeya", "skanda", "murugan"],
    },
    "Durga": {
        "sanskrit": "Durga",
        "telugu": "దుర్గా",
        "summary": (
            "The warrior goddess who embodies divine power; in the Devi Mahatmya "
            "she slays the buffalo demon Mahishasura."
        ),
        "aliases": ["durga", "shakti"],
    },
    "Kali": {
        "sanskrit": "Kali",
        "telugu": "కాళి",
        "summary": (
            "A fierce form of the divine feminine associated with time, destruction "
            "of evil, and transcendence of fear."
        ),
        "aliases": ["kali"],
    },
    "Krishna": {
        "sanskrit": "Krishna",
        "telugu": "కృష్ణ",
        "summary": (
            "An avatar of Vishnu in the Mahabharata tradition: child of Devaki and "
            "Vasudeva, cowherd of Vrindavan, and guide of Arjuna in the Bhagavad Gita."
        ),
        "aliases": ["krishna", "kanna", "govinda"],
    },
    "Rama": {
        "sanskrit": "Rama",
        "telugu": "రామ",
        "summary": (
            "An avatar of Vishnu and hero of the Ramayana: exiled prince of Ayodhya, "
            "husband of Sita, and slayer of the demon king Ravana."
        ),
        "aliases": ["rama", "ram"],
    },
}

ASURAS = {
    "Hiranyakashipu": {
        "sanskrit": "Hiranyakashipu",
        "telugu": "హిరణ్యకాషిపు",
        "summary": (
            "A demon king granted near-invulnerability by boons; he persecuted his "
            "devotee son Prahlada until Vishnu killed him as Narasimha."
        ),
        "aliases": ["hiranyakashipu"],
    },
    "Hiranyaksha": {
        "sanskrit": "Hiranyaksha",
        "telugu": "హిరణ్యాక్ష",
        "summary": (
            "A demon who seized the earth and dragged it into the cosmic ocean; "
            "Vishnu rescued her in the Varaha (boar) avatar."
        ),
        "aliases": ["hiranyaksha"],
    },
    "Ravana": {
        "sanskrit": "Ravana",
        "telugu": "రావణ",
        "summary": (
            "The learned demon king of Lanka and antagonist of the Ramayana; he "
            "abducted Sita, and Rama defeated him with Hanuman's help. Ravana is also "
            "remembered as a great scholar and a devotee of Shiva."
        ),
        "aliases": ["ravana"],
    },
    "Kumbhakarna": {
        "sanskrit": "Kumbhakarna",
        "telugu": "కుంభకర్ణ",
        "summary": (
            "Ravana's giant brother, who slept for most of the year; he advised "
            "against abducting Sita and fought loyally for his brother."
        ),
        "aliases": ["kumbhakarna"],
    },
    "Mahishasura": {
        "sanskrit": "Mahishasura",
        "telugu": "మహిషాసుర",
        "summary": (
            "A buffalo demon granted a boon that neither man nor god could kill him; "
            "Durga defeated him after a fierce battle."
        ),
        "aliases": ["mahishasura"],
    },
    "Bakasura": {
        "sanskrit": "Bakasura",
        "telugu": "బకాసుర",
        "summary": (
            "A man-eating demon in the Mahabharata tradition, defeated by Krishna "
            "during the Pandavas' exile."
        ),
        "aliases": ["bakasura"],
    },
    "Putana": {
        "sanskrit": "Putana",
        "telugu": "పుతాన",
        "summary": (
            "A demoness sent to kill the infant Krishna; he drained her of poison "
            "and she died."
        ),
        "aliases": ["putana"],
    },
    "Vibhishana": {
        "sanskrit": "Vibhishana",
        "telugu": "విభీషణ",
        "summary": (
            "Ravana's righteous brother, who opposed the abduction of Sita and joined "
            "Rama; crowned king of Lanka after the war."
        ),
        "aliases": ["vibhishana"],
    },
}

DEVOTEES = {
    "Prahlada": {
        "sanskrit": "Prahlada",
        "telugu": "ప్రహ్లాద",
        "summary": (
            "A child devotee of Vishnu in the Narasimha story; he remained devoted "
            "despite his father Hiranyakashipu's persecution."
        ),
        "aliases": ["prahlada"],
    },
}

AVATARS = [
    {"name": "Matsya", "telugu": "మాత్య", "summary": "the fish; saved the Vedas and Manu from the flood."},
    {"name": "Kurma", "telugu": "కూర", "summary": "the tortoise; supported Mount Mandara during the churning of the ocean."},
    {"name": "Varaha", "telugu": "వరాహ", "summary": "the boar; lifted the earth from the cosmic ocean."},
    {"name": "Narasimha", "telugu": "నరసింహ", "summary": "the man-lion; protected Prahlada and ended Hiranyakashipu's tyranny."},
    {"name": "Vamana", "telugu": "వామన", "summary": "the dwarf; outwitted the generous demon king Bali."},
    {"name": "Parashurama", "telugu": "పరశురామ", "summary": "the axe-bearing Brahmin warrior; tradition associates him with testing kings' power."},
    {"name": "Rama", "telugu": "రామ", "summary": "the prince of Ayodhya and hero of the Ramayana."},
    {"name": "Krishna", "telugu": "కృష్ణ", "summary": "the teacher of the Bhagavad Gita and guide of the Pandavas."},
    {"name": "Buddha / Balarama", "telugu": "బుద్ధుడు / బలరామ", "summary": "lists vary by tradition; some traditions include Buddha, others Balarama in this position."},
    {"name": "Kalki", "telugu": "కల్కి", "summary": "the future avatar associated with the end of an age."},
]

EPICS = {
    "Mahabharata": {
        "sanskrit": "Mahabharata",
        "telugu": "మహాభారతం",
        "summary": (
            "The great epic of the Pandava and Kaurava cousins, the hundred-year war "
            "at Kurukshetra, and the Bhagavad Gita's dialogue between Krishna and Arjuna. "
            "It is also the story of exile, duty, and the consequences of ambition."
        ),
        "aliases": ["mahabharata", "maha bharata"],
    },
    "Ramayana": {
        "sanskrit": "Ramayana",
        "telugu": "రామాయణం",
        "summary": (
            "The epic of Rama, Sita and Hanuman: exile, the abduction of Sita by "
            "Ravana, the alliance with Sugriva, and the war in Lanka. Traditionally "
            "attributed to Valmiki."
        ),
        "aliases": ["ramayana", "valmiki"],
    },
    "Bhagavad Gita": {
        "sanskrit": "Bhagavad Gita",
        "telugu": "భాగవద్గీత",
        "summary": (
            "The dialogue between Krishna and Arjuna on the eve of the Kurukshetra "
            "war, discussing duty, action, devotion, and the nature of the self."
        ),
        "aliases": ["gita", "bhagavad gita"],
    },
}

THEMES = {
    "dharma": {
        "telugu": "ధర్మం",
        "summary": (
            "Righteousness, duty, and the order that sustains individual and social "
            "life; the epics show its complexity through characters who must weigh "
            "competing obligations."
        ),
        "example": "Yudhishthira's dilemmas in the Mahabharata; Rama's acceptance of exile.",
    },
    "karma": {
        "telugu": "కర్మం",
        "summary": (
            "The principle that actions carry consequences across time; in the "
            "Gita, Krishna counsels acting without attachment to results."
        ),
        "example": "The Bhagavad Gita's teaching on disciplined action.",
    },
    "bhakti": {
        "telugu": "భక్తి",
        "summary": (
            "Devotion and loving surrender to the divine; the tradition celebrates "
            "figures whose devotion transcends circumstance."
        ),
        "example": "Hanuman's devotion to Rama; Prahlada's devotion to Vishnu.",
    },
    "ahimsa": {
        "telugu": "అహింస",
        "summary": (
            "Non-violence and compassion; interpreted differently across texts and "
            "eras, and tested against the epics' wars and conflicts."
        ),
        "example": "The tension between ahimsa and the Kurukshetra war is a classic debate.",
    },
    "tapas": {
        "telugu": "తపస్సు",
        "summary": (
            "Austerity and disciplined effort; many stories show ascetic power, and "
            "others warn against pride or coercion disguised as piety."
        ),
        "example": "Ascetic figures in both deva and asura lineages.",
    },
}

_PATTERNS = (
    r"\bmah?abharata\b",
    r"\bramayana\b",
    r"\bbhagavad\s+gita\b",
    r"\bgita\b",
    r"\bavatar",
    r"\bdash?avatara\b",
    r"\bkrishna\b",
    r"\brama\b",
    r"\bshiva\b",
    r"\bvishnu\b",
    r"\bbrahma\b",
    r"\bhanuman\b",
    r"\bganesha\b",
    r"\bdurga\b",
    r"\bkali\b",
    r"\blakshmi\b",
    r"\bsaraswati\b",
    r"\bparvati\b",
    r"\bdevatas?\b",
    r"\bdharma\b",
    r"\bkarma\b",
    r"\bbhakti\b",
    r"\bahimsa\b",
    r"\btapas\b",
    r"\basuras?\b",
    r"\brakshasas?\b",
    r"\bravana\b",
    r"\bkumbhakarna\b",
    r"\bmahishasura\b",
    r"\bhiranyakashipu\b",
    r"\bhiranyaksha\b",
    r"\bbakasura\b",
    r"\bvibhishana\b",
    r"\bprahlada\b",
    r"\bమహాభారతం",
    r"\bరామాయణం",
    r"\bశివుడు",
    r"\bవిష్ణువు",
    r"\bబ్రహ్మ",
    r"\bహనుమాం",
    r"\bగణేశు",
    r"\bదేవతలు",
    r"\bరాక్షసులు",
    r"\bఅవతారాలు",
)


class MythologySpecialist:
    """Answers questions about deities, demons, epics and ethical themes."""

    name = "mythology"

    def __init__(self, config: Config | None = None):
        self.config = config or Config()

    def handles(self, text: str) -> bool:
        lowered = (text or "").lower()
        return any(re.search(pattern, lowered) for pattern in _PATTERNS)

    def execute(self, text: str, speak_output: bool = False, assume_yes: bool = False) -> DelegatedResponse:
        lowered = (text or "").lower()
        try:
            if self._asks_epic(lowered):
                return self._epic_response(lowered)
            if self._asks_avatars(lowered):
                return self._avatar_response()
            if self._asks_theme(lowered):
                return self._theme_response(lowered)
            name, entry = self._find_entity(lowered)
            if entry is not None:
                return self._entity_response(name, entry)
            return self._fallback_response(lowered)
        except Exception as exc:
            return DelegatedResponse(
                f"Could not answer that: {exc}",
                False,
                False,
                self.name,
                "mythology",
            )

    # ------------------------------------------------------------ branches ---

    def _asks_epic(self, lowered: str) -> bool:
        return any(keyword in lowered for keyword in ("mahabharata", "ramayana", "gita", "భాగవద్గీత"))

    def _asks_avatars(self, lowered: str) -> bool:
        return "avatar" in lowered or "dasha" in lowered or "daśa" in lowered or "అవతారాలు" in lowered

    def _asks_theme(self, lowered: str) -> bool:
        return any(keyword in lowered for keyword in ("dharma", "karma", "bhakti", "ahimsa", "tapas", "ధర్మం", "కర్మం"))

    def _epic_response(self, lowered: str) -> DelegatedResponse:
        if "mahabharata" in lowered or "మహాభారతం" in lowered:
            entry = EPICS["Mahabharata"]
        elif "ramayana" in lowered or "రామాయణం" in lowered:
            entry = EPICS["Ramayana"]
        else:
            entry = EPICS["Bhagavad Gita"]
        return DelegatedResponse(
            f"{entry['sanskrit']} ({entry['telugu']}): {entry['summary']}",
            True,
            False,
            self.name,
            "mythology",
        )

    def _avatar_response(self) -> DelegatedResponse:
        lines = ["The ten avatars (lists vary by tradition):"]
        for avatar in AVATARS:
            lines.append(f"• {avatar['name']} ({avatar['telugu']}) — {avatar['summary']}")
        return DelegatedResponse("\n".join(lines), True, False, self.name, "mythology")

    def _theme_response(self, lowered: str) -> DelegatedResponse:
        for keyword, entry in THEMES.items():
            if keyword in lowered or entry["telugu"] in lowered:
                return DelegatedResponse(
                    f"{entry['telugu'].title()}: {entry['summary']} Example: {entry['example']}",
                    True,
                    False,
                    self.name,
                    "mythology",
                )
        return self._fallback_response(lowered)

    def _entity_response(self, name: str, entry: dict) -> DelegatedResponse:
        label = f"{entry['sanskrit']} ({entry['telugu']})"
        return DelegatedResponse(
            f"{label}: {entry['summary']}",
            True,
            False,
            self.name,
            "mythology",
        )

    def _find_entity(self, lowered: str):
        candidates = []
        for collection in (DEVOTEES, ASURAS, DEVATAS):
            for name, entry in collection.items():
                for alias in entry.get("aliases", [name.lower()]):
                    candidates.append((len(alias), alias, name, entry))
        candidates.sort(reverse=True)
        for length, alias, name, entry in candidates:
            if re.search(rf"\b{re.escape(alias)}\b", lowered):
                return name, entry
        return None, None

    def _fallback_response(self, lowered: str) -> DelegatedResponse:
        return DelegatedResponse(
            "I have a curated entry for major figures in the Ramayana, Mahabharata, "
            "and the Trimurti tradition. Ask about a specific deity, demon, epic, "
            "or theme — for example 'tell me about Hanuman' or 'what is dharma'.",
            True,
            False,
            self.name,
            "mythology",
        )

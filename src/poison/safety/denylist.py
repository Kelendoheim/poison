"""Topic denylist.

Persona noise originates from the user's own IP and browser, so it can reflect on
the user. Sensitive subjects are never assigned to personas and never navigated to.
The check applies to topics from any source, including a future remote feed, and
to page titles and URLs at navigation time.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

DENIED_CATEGORIES: frozenset[str] = frozenset(
    {
        "health",
        "medical",
        "mental_health",
        "legal",
        "adult",
        "dating",
        "gambling",
        "weapons",
        "drugs",
        "debt",
        "financial_distress",
        "politics",
        "religion",
        "extremism",
        "immigration",
        "sexuality",
        "crime",
    }
)

# Matched as word prefixes ("diagnos" matches "diagnosis").
DENIED_PREFIXES: tuple[str, ...] = (
    "abortion",
    "addiction",
    "bankrupt",
    "betting",
    "cancer",
    "casino",
    "diagnos",
    "divorce",
    "firearm",
    "lawsuit",
    "loans",
    "overdose",
    "pornograph",
    "pregnan",
    "rehab",
    "suicid",
    "therap",
)

# Matched as whole words only, so "hiv" does not match "hive".
DENIED_WORDS: tuple[str, ...] = ("gun", "guns", "hiv", "loan", "porn", "std", "stds", "xxx")

_WORD = re.compile(r"[a-z0-9]+")


class Denylist:
    def __init__(
        self,
        categories: Iterable[str] = DENIED_CATEGORIES,
        prefixes: Iterable[str] = DENIED_PREFIXES,
        words: Iterable[str] = DENIED_WORDS,
    ) -> None:
        self.categories = frozenset(c.lower() for c in categories)
        self.prefixes = tuple(p.lower() for p in prefixes)
        self.words = frozenset(w.lower() for w in words)

    def mentions_denied(self, text: str) -> bool:
        for word in _WORD.findall(text.lower()):
            if word in self.words or word.startswith(self.prefixes):
                return True
        return False

    def is_denied(self, topic_id: str, category: str = "", label: str = "") -> bool:
        if category.lower() in self.categories:
            return True
        return self.mentions_denied(f"{topic_id} {label}")


DEFAULT_DENYLIST = Denylist()

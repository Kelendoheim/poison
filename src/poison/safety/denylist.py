"""Topic denylist.

Persona noise originates from the user's own IP, so it can reflect on the user.
Sensitive subjects are never assigned to personas and (later) never navigated to.
The check is applied to topics from any source, including a future remote feed.
"""

from __future__ import annotations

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

# Keyword backstop for topics whose category is wrong or missing.
DENIED_KEYWORDS: tuple[str, ...] = (
    "abortion",
    "addiction",
    "bankrupt",
    "cancer",
    "casino",
    "diagnos",
    "divorce",
    "firearm",
    "gun",
    "hiv",
    "lawsuit",
    "loan",
    "pregnan",
    "porn",
    "rehab",
    "std",
    "suicide",
    "therapy",
)


class Denylist:
    def __init__(
        self,
        categories: Iterable[str] = DENIED_CATEGORIES,
        keywords: Iterable[str] = DENIED_KEYWORDS,
    ) -> None:
        self.categories = frozenset(c.lower() for c in categories)
        self.keywords = tuple(k.lower() for k in keywords)

    def is_denied(self, topic_id: str, category: str = "", label: str = "") -> bool:
        if category.lower() in self.categories:
            return True
        words = " ".join((topic_id, label)).lower().replace("_", " ").replace("-", " ").split()
        return any(w.startswith(k) for w in words for k in self.keywords)


DEFAULT_DENYLIST = Denylist()

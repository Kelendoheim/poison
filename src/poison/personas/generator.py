"""Rule-based household generator. Deterministic for a given seed; no network, no LLM."""

from __future__ import annotations

import secrets
from collections.abc import Iterable, Sequence
from datetime import date, timedelta
from random import Random
from uuid import UUID

from poison.personas.schema import (
    AgeBand,
    Archetype,
    Demographics,
    Device,
    Dist,
    Habits,
    Household,
    Interest,
    Persona,
    Window,
)
from poison.personas.taxonomy import BUILTIN_TAXONOMY, Topic
from poison.safety.denylist import DEFAULT_DENYLIST, Denylist

ARCHETYPES: tuple[Archetype, ...] = ("early_bird", "office", "night_owl", "weekender")

# (weekday windows, weekend windows) in local hours.
_SCHEDULES: dict[Archetype, tuple[list[tuple[int, int]], list[tuple[int, int]]]] = {
    "early_bird": ([(6, 8), (17, 19)], [(7, 11), (15, 17)]),
    "office": ([(7, 8), (12, 13), (19, 22)], [(10, 13), (19, 23)]),
    "night_owl": ([(0, 1), (13, 14), (21, 24)], [(0, 2), (11, 14), (22, 24)]),
    "weekender": ([(20, 22)], [(9, 12), (14, 18), (20, 23)]),
}

# (session minutes mean, pages per session mean, dwell seconds mean)
_PACE: dict[Archetype, tuple[float, float, float]] = {
    "early_bird": (15, 6, 45),
    "office": (12, 5, 35),
    "night_owl": (30, 10, 60),
    "weekender": (25, 8, 50),
}

_AGE_BANDS: tuple[AgeBand, ...] = ("18-24", "25-34", "35-44", "45-54", "55-64", "65+")
_AGE_WEIGHTS = (12, 22, 20, 18, 15, 13)

_VIEWPORTS = ((1280, 720), (1366, 768), (1440, 900), (1536, 864), (1600, 900), (1920, 1080))

_NAMES = (
    "Avery", "Blair", "Casey", "Devon", "Emerson", "Finley", "Harper", "Jordan",
    "Kendall", "Logan", "Morgan", "Parker", "Quinn", "Reese", "Rowan", "Sage",
    "Skyler", "Taylor", "Wren", "Ellis",
)  # fmt: skip

MIN_LIFESPAN_DAYS = 45
MAX_LIFESPAN_DAYS = 120
MIN_RETIRE_GAP_DAYS = 7


class RuleBasedGenerator:
    def __init__(
        self,
        taxonomy: Iterable[Topic] = BUILTIN_TAXONOMY,
        denylist: Denylist = DEFAULT_DENYLIST,
    ) -> None:
        self.topics: tuple[Topic, ...] = tuple(
            t for t in taxonomy if not denylist.is_denied(t.id, t.category, t.label)
        )
        if len(self.topics) < 12:
            raise ValueError("taxonomy too small after denylist filtering")

    # ---- household -------------------------------------------------------

    def household(
        self,
        size: int = 3,
        seed: int | None = None,
        today: date | None = None,
        timezone: str = "UTC",
        locale: str = "en-US",
    ) -> Household:
        if not 1 <= size <= 4:
            raise ValueError("household size must be 1..4")
        seed = secrets.randbits(63) if seed is None else seed
        today = today or date.today()
        rng = Random(seed)

        archetypes = rng.sample(ARCHETYPES, size)
        personas: list[Persona] = []
        for archetype in archetypes:
            personas.append(
                self.persona(
                    rng,
                    today=today,
                    timezone=timezone,
                    locale=locale,
                    archetype=archetype,
                    housemates=personas,
                )
            )
        return Household(
            seed=seed,
            created_at=today,
            locale=locale,
            timezone=timezone,
            personas=personas,
        )

    # ---- single persona --------------------------------------------------

    def persona(
        self,
        rng: Random,
        *,
        today: date,
        timezone: str,
        locale: str,
        archetype: Archetype | None = None,
        housemates: Sequence[Persona] = (),
    ) -> Persona:
        archetype = archetype or rng.choice(ARCHETYPES)
        taken_names = {p.display_name for p in housemates}
        name = rng.choice([n for n in _NAMES if n not in taken_names])
        return Persona(
            id=UUID(int=rng.getrandbits(128), version=4),
            display_name=name,
            seed=rng.getrandbits(63),
            created_at=today,
            retire_at=self._retire_date(rng, today, housemates),
            demographics=Demographics(
                age_band=rng.choices(_AGE_BANDS, weights=_AGE_WEIGHTS)[0],
                locale=locale,
                timezone=timezone,
            ),
            interests=self._interests(rng, housemates),
            habits=self._habits(rng, archetype),
            device=self._device(rng),
        )

    def _retire_date(self, rng: Random, today: date, housemates: Sequence[Persona]) -> date:
        taken = sorted(p.retire_at for p in housemates)
        for _ in range(200):
            candidate = today + timedelta(days=rng.randint(MIN_LIFESPAN_DAYS, MAX_LIFESPAN_DAYS))
            if all(abs((candidate - t).days) >= MIN_RETIRE_GAP_DAYS for t in taken):
                return candidate
        # Fall back to the first free slot after the latest retirement.
        return max([today + timedelta(days=MIN_LIFESPAN_DAYS), *taken]) + timedelta(
            days=MIN_RETIRE_GAP_DAYS
        )

    def _interests(self, rng: Random, housemates: Sequence[Persona]) -> list[Interest]:
        used = {i.topic for p in housemates for i in p.interests}
        fresh = [t for t in self.topics if t.id not in used]
        count = rng.randint(3, 6)
        # Real people cluster: anchor on one category, then add others.
        anchor = rng.choice(sorted({t.category for t in fresh}))
        anchored = [t for t in fresh if t.category == anchor]
        picks = rng.sample(anchored, min(2, len(anchored)))
        # Housemates may share at most one interest.
        if used and rng.random() < 0.5:
            picks.append(rng.choice([t for t in self.topics if t.id in used]))
        rest = [t for t in fresh if t not in picks]
        picks += rng.sample(rest, max(0, count - len(picks)))

        raw = [rng.gammavariate(1.2, 1.0) + 0.05 for _ in picks]
        total = sum(raw)
        weights = [r / total for r in raw]
        weights[-1] = 1.0 - sum(weights[:-1])  # exact normalization
        return [
            Interest(topic=t.id, weight=w, drift_rate=round(rng.uniform(0.01, 0.08), 4))
            for t, w in zip(picks, weights, strict=True)
        ]

    def _habits(self, rng: Random, archetype: Archetype) -> Habits:
        weekday, weekend = _SCHEDULES[archetype]
        active: dict[int, list[Window]] = {}
        for day in range(7):
            base = weekend if day >= 5 else weekday
            windows = [self._jitter(rng, s, e) for s, e in base if rng.random() > 0.1]
            active[day] = _merge(windows)
        if not any(active.values()):
            active[rng.randrange(7)] = [Window(start=19, end=21)]

        session, pages, dwell = _PACE[archetype]
        scale = rng.uniform(0.75, 1.3)
        return Habits(
            archetype=archetype,
            active_hours=active,
            session_minutes=_dist(session * scale, 0.4, 3, 90),
            pages_per_session=_dist(pages * scale, 0.4, 1, 40),
            dwell_seconds=_dist(dwell * rng.uniform(0.8, 1.25), 0.6, 5, 600),
            search_style=rng.choice(("terse", "conversational", "typo_prone")),
        )

    @staticmethod
    def _jitter(rng: Random, start: int, end: int) -> Window:
        s = min(23, max(0, start + rng.choice((-1, 0, 0, 1))))
        e = min(24, max(1, end + rng.choice((-1, 0, 0, 1))))
        if s >= e:
            s, e = start, end
        return Window(start=s, end=e)

    @staticmethod
    def _device(rng: Random) -> Device:
        w, h = rng.choice(_VIEWPORTS)
        return Device(viewport_width=w, viewport_height=h)


def _dist(mean: float, rel_sd: float, low: float, high: float) -> Dist:
    mean = min(high, max(low, mean))
    return Dist(mean=round(mean, 2), sd=round(mean * rel_sd, 2), low=low, high=high)


def _merge(windows: list[Window]) -> list[Window]:
    merged: list[Window] = []
    for w in sorted(windows, key=lambda w: w.start):
        if merged and w.start <= merged[-1].end:
            last = merged.pop()
            w = Window(start=last.start, end=max(last.end, w.end))
        merged.append(w)
    return merged

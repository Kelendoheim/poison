"""Session planner. A plan is a pure function of (persona, day, index)."""

from __future__ import annotations

from datetime import date
from random import Random
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from poison.behavior.catalog import TOPIC_KEYWORDS, TOPIC_SITES
from poison.personas.drift import interests_on
from poison.personas.schema import Persona

HARD_MAX_PAGES = 15


class SessionPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    persona_id: UUID
    persona_name: str
    day: date
    index: int = Field(ge=0)
    seed: int = Field(ge=0)
    topic: str
    keywords: tuple[str, ...]
    start_url: str
    fallback_urls: tuple[str, ...] = ()
    dwell_seconds: tuple[float, ...] = Field(min_length=1)

    @property
    def pages(self) -> int:
        return len(self.dwell_seconds)

    @property
    def planned_seconds(self) -> float:
        return sum(self.dwell_seconds)


def plan_session(
    persona: Persona, day: date, index: int = 0, max_pages: int | None = None
) -> SessionPlan:
    rng = Random(f"{persona.seed}:{day.isoformat()}:{index}")
    interests = [i for i in interests_on(persona, day) if i.topic in TOPIC_SITES]
    if not interests:
        raise ValueError(f"persona {persona.display_name} has no browsable interests")
    topic = rng.choices([i.topic for i in interests], weights=[i.weight for i in interests])[0]

    sites = list(TOPIC_SITES[topic])
    rng.shuffle(sites)

    habits = persona.habits
    cap = min(HARD_MAX_PAGES, max_pages or HARD_MAX_PAGES)
    pages = max(1, min(cap, round(habits.pages_per_session.sample(rng))))
    budget = habits.session_minutes.sample(rng) * 60
    dwell: list[float] = []
    for _ in range(pages):
        d = round(habits.dwell_seconds.sample(rng), 1)
        if dwell and sum(dwell) + d > budget:
            break
        dwell.append(d)

    return SessionPlan(
        persona_id=persona.id,
        persona_name=persona.display_name,
        day=day,
        index=index,
        seed=rng.getrandbits(63),
        topic=topic,
        keywords=TOPIC_KEYWORDS.get(topic, (topic.replace("_", " "),)),
        start_url=sites[0],
        fallback_urls=tuple(sites[1:]),
        dwell_seconds=tuple(dwell),
    )

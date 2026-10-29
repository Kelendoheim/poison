"""Persona and household schema (persona.json)."""

from __future__ import annotations

import math
import random
from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = 1

AgeBand = Literal["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
Archetype = Literal["early_bird", "office", "night_owl", "weekender"]
SearchStyle = Literal["terse", "conversational", "typo_prone"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Dist(_Model):
    """Truncated normal distribution."""

    mean: float = Field(gt=0)
    sd: float = Field(ge=0)
    low: float = Field(ge=0)
    high: float

    @model_validator(mode="after")
    def _bounds(self) -> Dist:
        if not self.low <= self.mean <= self.high:
            raise ValueError("require low <= mean <= high")
        return self

    def sample(self, rng: random.Random) -> float:
        return min(self.high, max(self.low, rng.gauss(self.mean, self.sd)))


class Window(_Model):
    """Active window [start, end) in local hours."""

    start: int = Field(ge=0, le=23)
    end: int = Field(ge=1, le=24)

    @model_validator(mode="after")
    def _order(self) -> Window:
        if self.start >= self.end:
            raise ValueError("window start must be before end")
        return self


class Interest(_Model):
    topic: str
    weight: float = Field(gt=0, le=1)
    drift_rate: float = Field(ge=0, le=0.25)


class Habits(_Model):
    archetype: Archetype
    # weekday (0=Monday .. 6=Sunday) -> windows; JSON keys are strings.
    active_hours: dict[int, list[Window]]
    session_minutes: Dist
    pages_per_session: Dist
    dwell_seconds: Dist
    search_style: SearchStyle

    @model_validator(mode="after")
    def _schedule(self) -> Habits:
        if set(self.active_hours) != set(range(7)):
            raise ValueError("active_hours must cover weekdays 0..6")
        if not any(self.active_hours.values()):
            raise ValueError("persona must be active at least once a week")
        for windows in self.active_hours.values():
            ordered = sorted(windows, key=lambda w: w.start)
            for a, b in zip(ordered, ordered[1:], strict=False):
                if a.end > b.start:
                    raise ValueError("active windows overlap")
        return self


class Demographics(_Model):
    age_band: AgeBand
    locale: str
    timezone: str


class Device(_Model):
    """Window size only. The user agent comes from the real browser; never spoofed."""

    viewport_width: int = Field(ge=800, le=3840)
    viewport_height: int = Field(ge=600, le=2160)


class Persona(_Model):
    schema_version: int = SCHEMA_VERSION
    id: UUID
    display_name: str
    seed: int = Field(ge=0)
    created_at: date
    retire_at: date
    demographics: Demographics
    interests: list[Interest] = Field(min_length=2)
    habits: Habits
    device: Device

    @model_validator(mode="after")
    def _check(self) -> Persona:
        if self.retire_at <= self.created_at:
            raise ValueError("retire_at must be after created_at")
        topics = [i.topic for i in self.interests]
        if len(set(topics)) != len(topics):
            raise ValueError("duplicate interest topics")
        if not math.isclose(sum(i.weight for i in self.interests), 1.0, abs_tol=1e-6):
            raise ValueError("interest weights must sum to 1")
        return self

    def top_interests(self, n: int = 3) -> list[Interest]:
        return sorted(self.interests, key=lambda i: i.weight, reverse=True)[:n]


class Household(_Model):
    schema_version: int = SCHEMA_VERSION
    seed: int = Field(ge=0)
    created_at: date
    locale: str
    timezone: str
    personas: list[Persona] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def _check(self) -> Household:
        ids = [p.id for p in self.personas]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate persona ids")
        names = [p.display_name for p in self.personas]
        if len(set(names)) != len(names):
            raise ValueError("duplicate persona names")
        for p in self.personas:
            if (p.demographics.locale, p.demographics.timezone) != (self.locale, self.timezone):
                raise ValueError("housemates must share the household locale and timezone")
        return self

    def find(self, key: str) -> Persona | None:
        key = key.lower()
        for p in self.personas:
            if p.display_name.lower() == key or str(p.id).startswith(key):
                return p
        return None

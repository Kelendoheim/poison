"""Interest drift: a mean-reverting random walk on log-weights.

Deterministic for (persona.seed, day). Mean reversion keeps a persona recognizably
itself while its interests wander, which is how real people look over weeks.
"""

from __future__ import annotations

import math
from datetime import date
from random import Random

from poison.personas.schema import Interest, Persona

REVERSION = 0.05
MAX_DAYS = 400


def interests_on(persona: Persona, day: date) -> list[Interest]:
    days = max(0, min((day - persona.created_at).days, MAX_DAYS))
    base = [math.log(i.weight) for i in persona.interests]
    logw = list(base)
    for d in range(1, days + 1):
        rng = Random(f"{persona.seed}:{d}")
        logw = [
            lw + REVERSION * (b - lw) + rng.gauss(0.0, i.drift_rate)
            for lw, b, i in zip(logw, base, persona.interests, strict=True)
        ]
    m = max(logw)
    raw = [math.exp(lw - m) for lw in logw]
    total = sum(raw)
    weights = [r / total for r in raw]
    weights[-1] = 1.0 - sum(weights[:-1])
    return [
        Interest(topic=i.topic, weight=w, drift_rate=i.drift_rate)
        for i, w in zip(persona.interests, weights, strict=True)
    ]

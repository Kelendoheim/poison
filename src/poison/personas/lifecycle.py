"""Persona lifecycle: active until retire_at, then replaced by a fresh housemate."""

from __future__ import annotations

import secrets
from datetime import date
from random import Random

from poison.personas.generator import RuleBasedGenerator
from poison.personas.schema import Household, Persona


def is_active(persona: Persona, today: date) -> bool:
    return persona.created_at <= today < persona.retire_at


def rotate(
    household: Household,
    today: date,
    generator: RuleBasedGenerator | None = None,
    seed: int | None = None,
) -> tuple[Household, list[Persona]]:
    """Replace retired personas. Returns (new household, retired personas)."""
    generator = generator or RuleBasedGenerator()
    rng = Random(secrets.randbits(63) if seed is None else seed)
    keep = [p for p in household.personas if is_active(p, today)]
    retired = [p for p in household.personas if not is_active(p, today)]
    for old in retired:
        keep.append(
            generator.persona(
                rng,
                today=today,
                timezone=household.timezone,
                locale=household.locale,
                archetype=old.habits.archetype,
                housemates=keep,
            )
        )
    return household.model_copy(update={"personas": keep}), retired

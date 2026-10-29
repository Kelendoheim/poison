from datetime import date, timedelta

from poison.personas.drift import interests_on
from poison.personas.generator import RuleBasedGenerator
from poison.personas.lifecycle import is_active, rotate

TODAY = date(2026, 10, 29)


def household(seed=5, size=3):
    return RuleBasedGenerator().household(size=size, seed=seed, today=TODAY)


def test_drift_deterministic_and_normalized():
    p = household().personas[0]
    day = TODAY + timedelta(days=30)
    a, b = interests_on(p, day), interests_on(p, day)
    assert a == b
    assert abs(sum(i.weight for i in a) - 1) < 1e-9
    assert [i.topic for i in a] == [i.topic for i in p.interests]


def test_drift_starts_at_base_and_is_gradual():
    p = household().personas[1]
    assert [round(i.weight, 9) for i in interests_on(p, TODAY)] == [
        round(i.weight, 9) for i in p.interests
    ]
    for d in range(1, 90):
        prev = interests_on(p, TODAY + timedelta(days=d - 1))
        cur = interests_on(p, TODAY + timedelta(days=d))
        assert sum(abs(x.weight - y.weight) for x, y in zip(prev, cur)) < 0.25


def test_drift_actually_moves():
    p = household().personas[0]
    later = interests_on(p, TODAY + timedelta(days=60))
    assert any(abs(a.weight - b.weight) > 0.01 for a, b in zip(p.interests, later))


def test_rotation_replaces_only_retired():
    h = household(size=3)
    first = min(h.personas, key=lambda p: p.retire_at)
    day = first.retire_at
    new, retired = rotate(h, day, seed=9)
    assert [p.id for p in retired] == [first.id]
    assert len(new.personas) == 3
    assert all(is_active(p, day) for p in new.personas)
    replacement = next(p for p in new.personas if p.id not in {q.id for q in h.personas})
    assert replacement.habits.archetype == first.habits.archetype
    assert replacement.created_at == day


def test_rotation_noop_when_nobody_due():
    h = household()
    new, retired = rotate(h, TODAY, seed=1)
    assert retired == [] and new == h

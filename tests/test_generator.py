from datetime import date
from itertools import combinations

import pytest

from poison.personas.generator import MIN_RETIRE_GAP_DAYS, RuleBasedGenerator
from poison.personas.taxonomy import BUILTIN_TAXONOMY, Topic
from poison.safety.denylist import DEFAULT_DENYLIST

TODAY = date(2026, 10, 29)


def make(seed=1, size=3):
    return RuleBasedGenerator().household(
        size=size, seed=seed, today=TODAY, timezone="America/New_York"
    )


def test_deterministic_for_seed():
    assert make(7).model_dump() == make(7).model_dump()


def test_different_seeds_differ():
    assert make(1).model_dump() != make(2).model_dump()


@pytest.mark.parametrize("seed", range(50))
def test_household_invariants(seed):
    h = make(seed, size=4)
    archetypes = [p.habits.archetype for p in h.personas]
    assert len(set(archetypes)) == len(archetypes)
    for a, b in combinations(h.personas, 2):
        shared = {i.topic for i in a.interests} & {i.topic for i in b.interests}
        assert len(shared) <= 1
    retire = sorted(p.retire_at for p in h.personas)
    assert all((b - a).days >= MIN_RETIRE_GAP_DAYS for a, b in zip(retire, retire[1:]))
    for p in h.personas:
        assert 3 <= len(p.interests) <= 7
        assert abs(sum(i.weight for i in p.interests) - 1) < 1e-9
        assert p.demographics.timezone == "America/New_York"
        for i in p.interests:
            assert not DEFAULT_DENYLIST.is_denied(i.topic)


def test_denied_topics_never_assigned():
    poisoned = [
        *BUILTIN_TAXONOMY,
        Topic("cancer_support", "Cancer support", "outdoors"),
        Topic("sports_betting", "Sports betting", "gambling"),
    ]
    gen = RuleBasedGenerator(taxonomy=poisoned)
    ids = {t.id for t in gen.topics}
    assert "cancer_support" not in ids and "sports_betting" not in ids
    for seed in range(30):
        h = gen.household(size=4, seed=seed, today=TODAY)
        assert not any(
            i.topic in {"cancer_support", "sports_betting"} for p in h.personas for i in p.interests
        )


def test_size_bounds():
    with pytest.raises(ValueError):
        RuleBasedGenerator().household(size=5, seed=1)


def test_schedule_is_valid_and_nonempty():
    for p in make(3, size=4).personas:
        windows = [w for ws in p.habits.active_hours.values() for w in ws]
        assert windows
        assert all(0 <= w.start < w.end <= 24 for w in windows)

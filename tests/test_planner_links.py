from datetime import date
from random import Random

import pytest

from poison.behavior.catalog import TOPIC_KEYWORDS, TOPIC_SITES
from poison.behavior.planner import HARD_MAX_PAGES, plan_session
from poison.browser.links import choose_link, is_navigable
from poison.personas.generator import RuleBasedGenerator
from poison.personas.taxonomy import BUILTIN_TAXONOMY
from poison.urls import same_site, site_of

DAY = date(2026, 11, 2)


def persona(seed=11, i=0):
    return RuleBasedGenerator().household(size=4, seed=seed, today=date(2026, 10, 29)).personas[i]


def test_catalog_covers_taxonomy():
    ids = {t.id for t in BUILTIN_TAXONOMY}
    assert ids == set(TOPIC_SITES) == set(TOPIC_KEYWORDS)
    for urls in TOPIC_SITES.values():
        assert len(urls) >= 2 and all(u.startswith("https://") for u in urls)


def test_plan_deterministic_and_bounded():
    p = persona()
    a, b = plan_session(p, DAY), plan_session(p, DAY)
    assert a == b
    assert 1 <= a.pages <= HARD_MAX_PAGES
    assert a.topic in {i.topic for i in p.interests}
    assert a.start_url in TOPIC_SITES[a.topic]
    assert plan_session(p, DAY, index=1) != a
    assert plan_session(p, DAY, max_pages=2).pages <= 2


def test_topic_choice_follows_interest_weights():
    p = persona(seed=3)
    counts = {}
    for i in range(600):
        t = plan_session(p, DAY, index=i).topic
        counts[t] = counts.get(t, 0) + 1
    top = max(p.interests, key=lambda x: x.weight).topic
    bottom = min(p.interests, key=lambda x: x.weight).topic
    assert counts.get(top, 0) > counts.get(bottom, 0)


@pytest.mark.parametrize(
    "host,site",
    [
        ("www.bbc.co.uk", "bbc.co.uk"),
        ("a.b.example.com", "example.com"),
        ("127.0.0.1", "127.0.0.1"),
    ],
)
def test_site_of(host, site):
    assert site_of(host) == site


def test_navigable_filters():
    base = "https://www.example.com/garden"
    assert is_navigable("https://example.com/garden/tomatoes", base)
    assert same_site("https://shop.example.com/x", base)
    assert not is_navigable("https://other.com/garden", base)
    assert not is_navigable("https://example.com/account/login", base)
    assert not is_navigable("https://example.com/cart", base)
    assert not is_navigable("https://example.com/files/guide.pdf", base)
    assert not is_navigable("https://example.com/casino-night", base)
    # Seen in a live run: commerce-adjacent pages are off-topic noise.
    assert not is_navigable("https://example.com/gift-redemption/", base)
    assert not is_navigable("https://example.com/pricing", base)
    assert not is_navigable("mailto:a@example.com", base)


def test_choose_link_prefers_topic_and_skips_visited():
    base = "https://example.com/"
    links = [
        ("/garden/how-to-grow-tomatoes", "How to grow tomatoes in pots"),
        ("/sports/scores", "Scores"),
        ("/login", "Sign in"),
        ("https://other.com/garden", "Off-site garden link"),
    ]
    rng = Random(1)
    picks = [choose_link(links, base, ("garden", "grow"), set(), rng) for _ in range(200)]
    assert set(picks) <= {
        "https://example.com/garden/how-to-grow-tomatoes",
        "https://example.com/sports/scores",
    }
    assert picks.count("https://example.com/garden/how-to-grow-tomatoes") > 150
    visited = {
        "https://example.com/garden/how-to-grow-tomatoes",
        "https://example.com/sports/scores",
    }
    assert choose_link(links, base, ("garden",), visited, rng) is None


def test_choose_link_respects_allowed_predicate():
    links = [
        ("/private/garden", "Private garden plans here"),
        ("/garden/beds", "Raised garden beds"),
    ]
    pick = choose_link(
        links,
        "https://example.com/",
        ("garden",),
        set(),
        Random(2),
        allowed=lambda u: "/private/" not in u,
    )
    assert pick == "https://example.com/garden/beds"

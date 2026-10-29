"""The Guard: every rule that can stop a navigation, in one place."""

from datetime import UTC, datetime, timedelta

import pytest

from poison.config import Limits, Settings
from poison.safety import killswitch
from poison.safety.guard import Guard
from poison.safety.limits import RateLimiter
from poison.store import Store, local_day

NOW = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)


@pytest.fixture
def store():
    with Store.open() as s:
        yield s


def make_guard(store, settings=None, now=NOW, **kwargs):
    return Guard(
        store=store,
        settings=settings or Settings(quiet_start_hour=0, quiet_end_hour=0),
        persona_id="p1",
        session="2026-11-02#0",
        now=lambda: now,
        **kwargs,
    )


def visit(store, url, when=NOW):
    store.record({"event": "visit", "url": url, "persona": "p1"}, now=when)


# --- session gate ----------------------------------------------------------


def test_a_fresh_install_may_start_a_session(store):
    assert make_guard(store).session_allowed().allowed


def test_pause_file_stops_everything(store):
    guard = make_guard(store)
    killswitch.pause("testing")
    assert guard.session_allowed().reason == "paused"
    verdict = guard.before_navigate("https://example.com/")
    assert verdict.reason == "paused" and verdict.fatal  # takes effect mid-session
    killswitch.resume()
    assert guard.session_allowed().allowed


def test_daily_page_budget_stops_sessions(store):
    settings = Settings(quiet_start_hour=0, quiet_end_hour=0, pages_per_day=3)
    guard = make_guard(store, settings)
    for i in range(3):
        visit(store, f"https://site{i}.com/a")
    assert guard.pages_remaining_today() == 0
    assert guard.session_allowed().reason == "daily_page_budget"
    assert guard.before_navigate("https://fresh.com/").fatal


def test_daily_session_budget_stops_sessions(store):
    settings = Settings(quiet_start_hour=0, quiet_end_hour=0, sessions_per_day=2)
    guard = make_guard(store, settings)
    for i in range(2):
        store.record(
            {"event": "session_start", "persona": f"p{i}"}, now=NOW - timedelta(hours=i + 1)
        )
    assert guard.session_allowed().reason == "daily_session_budget"


def test_quiet_hours_stop_scheduled_sessions_but_not_manual_ones(store):
    settings = Settings(quiet_start_hour=23, quiet_end_hour=7)
    night = datetime(2026, 11, 2, 2, 0, tzinfo=UTC).astimezone(UTC)
    scheduled = make_guard(store, settings, now=night)
    assert scheduled.session_allowed().reason in ("quiet_hours", "session_gap")
    manual = make_guard(store, settings, now=night, enforce_schedule=False)
    assert manual.session_allowed().allowed


@pytest.mark.parametrize("manual", [False, True])
def test_quiet_hours_are_rechecked_before_every_navigation(store, manual):
    clock = [datetime(2026, 11, 2, 22, 59, tzinfo=UTC)]
    guard = make_guard(
        store,
        Settings(quiet_start_hour=23, quiet_end_hour=7),
        tz=UTC,
        enforce_schedule=not manual,
    )
    guard.now = lambda: clock[0]
    assert guard.session_allowed().allowed
    assert guard.before_navigate("https://example.com/").allowed
    clock[0] = datetime(2026, 11, 2, 23, 0, tzinfo=UTC)
    asked = []
    guard.use_fetcher(lambda url: (asked.append(url) or 200, "User-agent: *\nAllow: /\n"))
    verdict = guard.before_navigate("https://example.com/next", entering=False)
    if manual:
        assert verdict.allowed
    else:
        assert verdict.reason == "quiet_hours" and verdict.fatal
        assert asked == []
    clock[0] = datetime(2026, 11, 3, 7, 0, tzinfo=UTC)
    assert guard.before_navigate("https://example.com/next", entering=False).allowed


def test_sessions_are_spaced_out(store):
    settings = Settings(
        quiet_start_hour=0, quiet_end_hour=0, limits=Limits(min_session_gap_minutes=45)
    )
    store.record({"event": "session_start"}, now=NOW - timedelta(minutes=10))
    assert make_guard(store, settings).session_allowed().reason == "session_gap"
    later = make_guard(store, settings, now=NOW + timedelta(minutes=50))
    assert later.session_allowed().allowed


def test_a_challenge_puts_the_household_in_back_off(store):
    store.record({"event": "challenge", "url": "https://strict.com/"}, now=NOW - timedelta(hours=2))
    assert make_guard(store).session_allowed().reason == "challenge_cooldown"
    after = make_guard(store, now=NOW + timedelta(hours=11))
    assert after.session_allowed().allowed


@pytest.mark.parametrize("manual", [False, True])
def test_household_challenge_is_rechecked_before_every_navigation(store, manual):
    guard = make_guard(store, enforce_schedule=not manual)
    clock = [NOW]
    guard.now = lambda: clock[0]
    assert guard.session_allowed().allowed
    assert guard.before_navigate("https://example.com/").allowed
    store.record({"event": "challenge", "persona": "another-persona"}, now=NOW)
    asked = []
    guard.use_fetcher(lambda url: (asked.append(url) or 200, "User-agent: *\nAllow: /\n"))
    verdict = guard.before_navigate("https://example.com/next", entering=False)
    assert verdict.reason == "challenge_cooldown" and verdict.fatal
    assert asked == []
    clock[0] += timedelta(hours=12)
    assert guard.before_navigate("https://example.com/next", entering=False).allowed


@pytest.mark.parametrize("manual", [False, True])
@pytest.mark.parametrize("seconds_past", [0, 1])
def test_window_deadline_stops_navigation_at_or_after_expiry(store, manual, seconds_past):
    guard = make_guard(store, enforce_schedule=not manual)
    clock = [NOW]
    guard.now = lambda: clock[0]
    guard.deadline_epoch = (NOW + timedelta(seconds=1)).timestamp()
    assert guard.before_navigate("https://example.com/").allowed
    clock[0] += timedelta(seconds=1 + seconds_past)
    asked = []
    guard.use_fetcher(lambda url: (asked.append(url) or 200, "User-agent: *\nAllow: /\n"))
    verdict = guard.before_navigate("https://example.com/next", entering=False)
    assert verdict.reason == "window_closed" and verdict.fatal
    assert asked == []


# --- per-URL gate ----------------------------------------------------------


def test_denylisted_urls_are_skipped_not_fatal(store):
    verdict = make_guard(store).before_navigate("https://example.com/casino-bonuses")
    assert verdict.reason == "denied_url" and not verdict.fatal


def test_domain_cooldown_applies_to_arrivals_not_to_on_site_hops(store):
    guard = make_guard(store)
    visit(store, "https://example.com/one", when=NOW - timedelta(minutes=5))
    assert guard.before_navigate("https://example.com/two", entering=True).reason == (
        "domain_cooldown"
    )
    # The link chooser stays on-site by design, so hops must stay allowed.
    assert guard.before_navigate("https://example.com/two", entering=False).allowed
    assert guard.link_allowed("https://example.com/two")


def test_cooldown_expires(store):
    guard = make_guard(store)
    visit(store, "https://example.com/one", when=NOW - timedelta(minutes=25))
    assert guard.before_navigate("https://example.com/two").allowed


def test_per_domain_daily_cap_stops_even_on_site_hops(store):
    settings = Settings(quiet_start_hour=0, quiet_end_hour=0, limits=Limits(domain_pages_per_day=2))
    guard = make_guard(store, settings)
    visit(store, "https://example.com/one")
    visit(store, "https://www.example.com/two")  # same registrable domain
    assert guard.before_navigate("https://example.com/three", entering=False).reason == (
        "domain_daily_cap"
    )
    assert guard.before_navigate("https://elsewhere.com/one").allowed


def test_robots_is_consulted_only_after_the_cheap_rules(store):
    asked = []

    def fetch(url):
        asked.append(url)
        return 200, "User-agent: *\nDisallow: /private/\n"

    guard = make_guard(store)
    killswitch.pause("stopped")
    guard.use_fetcher(fetch)
    assert guard.before_navigate("https://example.com/private/x").reason == "paused"
    assert asked == []  # a paused Poison fetches nothing at all
    killswitch.resume()
    assert guard.before_navigate("https://example.com/private/x").reason == "robots"
    assert guard.before_navigate("https://example.com/public").allowed


# --- after navigation ------------------------------------------------------


def test_challenge_page_is_fatal_and_recorded(store):
    guard = make_guard(store)
    verdict = guard.after_navigate("https://strict.com/", "Just a moment...", "", 503)
    assert verdict.fatal and verdict.reason == "challenge"
    assert store.count_today("challenge", day=local_day(NOW)) == 1
    # ... and the household now refuses to start new sessions.
    assert make_guard(store).session_allowed().reason == "challenge_cooldown"


def test_denylisted_title_skips_the_page(store):
    verdict = make_guard(store).after_navigate("https://news.com/x", "Casino bonuses", "", 200)
    assert verdict.reason == "denied_title" and not verdict.fatal


def test_ordinary_page_passes(store):
    assert (
        make_guard(store)
        .after_navigate("https://news.com/x", "Sourdough basics", "flour water salt", 200)
        .allowed
    )


# --- rate limiter in isolation --------------------------------------------


def test_rate_limiter_reports_why(store):
    limiter = RateLimiter(store, Limits(domain_cooldown_minutes=30, domain_pages_per_day=2))
    assert limiter.check("not a url", now=NOW) == "no_domain"
    visit(store, "https://example.com/a", when=NOW - timedelta(minutes=1))
    assert limiter.check("https://example.com/b", now=NOW) == "domain_cooldown"
    assert limiter.allows("https://example.com/b", now=NOW, entering=False)

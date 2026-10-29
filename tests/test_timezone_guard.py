"""Household civil-day accounting must not depend on the host timezone."""

import os
import time
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from poison.config import Limits, Settings
from poison.safety.guard import Guard
from poison.safety.limits import RateLimiter
from poison.store import Store

NOW = datetime(2026, 11, 2, 1, tzinfo=UTC)
HOUSEHOLD_TZ = ZoneInfo("America/Los_Angeles")


@pytest.fixture(autouse=True)
def host_timezone(request):
    original = os.environ.get("TZ")
    os.environ["TZ"] = getattr(request, "param", "UTC")
    time.tzset()
    try:
        yield
    finally:
        if original is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = original
        time.tzset()


@pytest.fixture
def store():
    with Store.open() as store:
        yield store


def make_guard(store, **kwargs):
    return Guard(
        store=store,
        settings=Settings(quiet_start_hour=0, quiet_end_hour=0),
        now=lambda: NOW,
        tz=HOUSEHOLD_TZ,
        **kwargs,
    )


@pytest.mark.parametrize(
    "event, counter", [("visit", "pages_today"), ("session_start", "sessions_today")]
)
def test_daily_counts_use_household_day_across_personas(store, event, counter):
    store.record({"event": event, "day": "2026-11-01", "persona": "other"}, now=NOW)
    store.record({"event": event, "day": "2026-11-02", "persona": "other"}, now=NOW)
    store.record({"event": event, "day": "2026-11-02", "persona": "other"}, now=NOW)
    assert getattr(make_guard(store, persona_id="p1"), counter)() == 1


def test_domain_cap_uses_household_day_even_when_timezone_is_set_after_creation(store):
    guard = Guard(
        store,
        Settings(quiet_start_hour=0, quiet_end_hour=0, limits=Limits(domain_pages_per_day=1)),
        now=lambda: NOW,
    )
    guard.tz = HOUSEHOLD_TZ
    store.record(
        {"event": "visit", "day": "2026-11-01", "url": "https://example.com/", "persona": "other"},
        now=NOW,
    )
    verdict = guard.before_navigate("https://www.example.com/next", entering=False)
    assert verdict.reason == "domain_daily_cap"
    assert not verdict.fatal


def test_rate_limiter_allows_accepts_household_timezone(store):
    store.record({"event": "visit", "day": "2026-11-01", "url": "https://example.com/"}, now=NOW)
    limiter = RateLimiter(store, Limits(domain_pages_per_day=1))
    assert not limiter.allows("https://example.com/next", NOW, False, tz=HOUSEHOLD_TZ)
    assert limiter.allows("https://example.com/next", NOW, False)


def test_record_uses_household_day_without_changing_event_instant(store):
    event = make_guard(store).record("visit", url="https://example.com/")
    assert event["day"] == "2026-11-01"
    assert event["ts_epoch"] == NOW.timestamp()
    assert store.recent()[0]["day"] == "2026-11-01"


@pytest.mark.parametrize("host_timezone", ["America/Los_Angeles"], indirect=True)
def test_unspecified_timezone_uses_host_day_for_records_and_all_limits(store):
    guard = Guard(
        store,
        Settings(
            quiet_start_hour=0,
            quiet_end_hour=0,
            pages_per_day=1,
            sessions_per_day=1,
            limits=Limits(domain_pages_per_day=1),
        ),
        now=lambda: NOW,
    )
    assert guard.record("visit", url="https://example.com/")["day"] == "2026-11-01"
    assert guard.record("session_start")["day"] == "2026-11-01"
    assert guard.pages_today() == 1
    assert guard.sessions_today() == 1
    assert guard.session_allowed().reason == "daily_page_budget"
    assert not RateLimiter(store, guard.settings.limits).allows(
        "https://example.com/next", NOW, False
    )


def test_household_budgets_and_domain_cap_reset_at_household_midnight(store):
    clock = [datetime(2026, 11, 2, 7, 59, 59, tzinfo=UTC)]
    guard = Guard(
        store,
        Settings(
            quiet_start_hour=0,
            quiet_end_hour=0,
            pages_per_day=1,
            sessions_per_day=1,
            limits=Limits(domain_pages_per_day=1, min_session_gap_minutes=0),
        ),
        now=lambda: clock[0],
        tz=HOUSEHOLD_TZ,
    )
    guard.record("session_start")
    assert guard.session_allowed().reason == "daily_session_budget"
    guard.record("visit", url="https://example.com/")
    assert guard.pages_remaining_today() == 0
    assert guard.session_allowed().reason == "daily_page_budget"
    clock[0] += timedelta(seconds=1)
    assert guard.pages_remaining_today() == 1
    assert guard.sessions_today() == 0
    assert guard.session_allowed().allowed
    assert guard.before_navigate("https://example.com/next", entering=False).allowed


def test_repeated_dst_hour_does_not_reset_household_daily_budget(store):
    clock = [datetime(2026, 11, 1, 8, 30, tzinfo=UTC)]
    guard = make_guard(store)
    guard.now = lambda: clock[0]
    assert guard.record("visit", url="https://example.com/")["day"] == "2026-11-01"
    assert clock[0].astimezone(HOUSEHOLD_TZ).fold == 0
    clock[0] += timedelta(hours=1)
    assert clock[0].astimezone(HOUSEHOLD_TZ).fold == 1
    assert guard.pages_today() == 1
    assert guard.record("visit", url="https://example.org/")["day"] == "2026-11-01"
    assert guard.pages_today() == 2


@pytest.mark.parametrize("robots_allows", [True, False])
@pytest.mark.parametrize(
    "boundary",
    ["quiet_hours", "window_closed", "paused", "challenge_cooldown", "daily_page_budget"],
)
def test_absolute_gates_are_rechecked_after_slow_robots_fetch(store, boundary, robots_allows):
    from poison.safety import killswitch

    clock = [datetime(2026, 11, 2, 22, 59, 59, tzinfo=UTC)]
    config = (
        Settings()
        if boundary == "quiet_hours"
        else Settings(quiet_start_hour=0, quiet_end_hour=0, pages_per_day=1)
    )
    guard = Guard(store, config, now=lambda: clock[0], tz=UTC)
    if boundary == "window_closed":
        guard.deadline_epoch = clock[0].timestamp() + 1

    def fetch(url):
        clock[0] += timedelta(seconds=2)
        if boundary == "paused":
            killswitch.pause("paused during robots lookup")
        elif boundary == "challenge_cooldown":
            guard.record("challenge", url="https://example.org/")
        elif boundary == "daily_page_budget":
            guard.record("visit", url="https://example.org/")
        rule = "Allow" if robots_allows else "Disallow"
        return 200, f"User-agent: *\n{rule}: /\n"

    guard.use_fetcher(fetch)
    verdict = guard.before_navigate("https://example.com/garden")
    assert not verdict.allowed and verdict.fatal
    assert verdict.reason == boundary

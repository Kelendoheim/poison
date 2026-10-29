"""Store, settings, run lock: the foundations budgets are built on."""

from datetime import UTC, datetime, timedelta

import pytest

from poison import runlock
from poison.config import (
    ACTIVITY_BUDGETS,
    Settings,
    load_settings,
    save_settings,
    update_settings,
)
from poison.store import SCHEMA_VERSION, Store, local_day


@pytest.fixture
def store():
    with Store.open() as s:
        yield s


def test_record_promotes_columns_and_keeps_extras(store):
    store.record({"event": "visit", "url": "https://www.example.co.uk/garden", "dwell": 4.5})
    (event,) = store.recent(5)
    assert event["event"] == "visit"
    assert event["domain"] == "example.co.uk"  # registrable domain, not the host
    assert event["dwell"] == 4.5
    assert event["day"] == local_day()


def test_record_requires_an_event_name(store):
    with pytest.raises(ValueError):
        store.record({"url": "https://example.com"})


def test_counts_are_per_day_and_per_domain(store):
    now = datetime.now(UTC)
    for _ in range(3):
        store.record({"event": "visit", "url": "https://example.com/a"}, now=now)
    store.record({"event": "visit", "url": "https://other.com/a"}, now=now)
    store.record({"event": "visit", "url": "https://example.com/old"}, now=now - timedelta(days=2))

    assert store.count_today("visit") == 4
    assert store.count_today("visit", domain="example.com") == 3
    assert store.count_today("visit", domain="nobody.com") == 0


def test_seconds_since_uses_the_latest_matching_event(store):
    now = datetime.now(UTC)
    store.record(
        {"event": "challenge", "url": "https://example.com/x"}, now=now - timedelta(hours=3)
    )
    assert store.seconds_since("challenge", now=now) == pytest.approx(3 * 3600, abs=2)
    assert store.seconds_since("challenge", now=now, domain="other.com") is None
    assert store.seconds_since("never_happened", now=now) is None


def test_schema_is_versioned_and_reopening_keeps_data(store):
    store.record({"event": "session_start"})
    assert store.conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    store.close()
    with Store.open() as reopened:
        assert reopened.count_today("session_start") == 1


def test_prune_drops_old_events_only(store):
    now = datetime.now(UTC)
    store.record({"event": "visit", "url": "https://a.com/1"}, now=now - timedelta(days=200))
    store.record({"event": "visit", "url": "https://a.com/2"}, now=now)
    assert store.prune(keep_days=120) == 1
    assert store.count_today("visit") == 1


def test_settings_round_trip_and_defaults():
    assert load_settings() == Settings()  # no file yet
    save_settings(Settings(activity="medium", quiet_start_hour=22, quiet_end_hour=6))
    loaded = load_settings()
    assert loaded.activity == "medium"
    assert loaded.budget == ACTIVITY_BUDGETS["medium"]


def test_settings_overrides_beat_the_activity_preset():
    settings = Settings(activity="low", pages_per_day=5)
    assert settings.budget.pages_per_day == 5
    assert settings.budget.sessions_per_day == ACTIVITY_BUDGETS["low"].sessions_per_day


def test_quiet_hours_wrap_midnight():
    s = Settings(quiet_start_hour=23, quiet_end_hour=7)
    at = lambda h: datetime(2026, 11, 2, h, 30)  # noqa: E731
    assert s.in_quiet_hours(at(23)) and s.in_quiet_hours(at(2)) and s.in_quiet_hours(at(6))
    assert not s.in_quiet_hours(at(7)) and not s.in_quiet_hours(at(15))
    assert not Settings(quiet_start_hour=0, quiet_end_hour=0).in_quiet_hours(at(3))


def test_update_settings_touches_nested_limits():
    update_settings(activity="high", domain_cooldown_minutes=5)
    loaded = load_settings()
    assert loaded.activity == "high"
    assert loaded.limits.domain_cooldown_minutes == 5
    assert loaded.limits.min_session_gap_minutes == 45  # untouched


def test_invalid_settings_are_rejected():
    with pytest.raises(ValueError):
        Settings(browser="firefox")
    with pytest.raises(ValueError):
        Settings(activity="extreme")


def test_session_lock_is_exclusive_then_released():
    with runlock.session_lock("first") as path:
        assert path.exists()
        assert runlock.read_lock().label == "first"
        with pytest.raises(runlock.SessionBusy), runlock.session_lock("second"):
            pass
    assert runlock.read_lock() is None


def test_stale_lock_is_reclaimed(monkeypatch):
    path = runlock.lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    old = (datetime.now(UTC) - timedelta(hours=9)).isoformat(timespec="seconds")
    path.write_text(f'{{"pid": 999999, "started_at": "{old}", "label": "zombie"}}')
    assert runlock.is_stale(runlock.read_lock())
    with runlock.session_lock("fresh"):
        assert runlock.read_lock().label == "fresh"


def test_lock_from_a_dead_process_is_stale():
    path = runlock.lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    path.write_text(f'{{"pid": 2147480000, "started_at": "{now}", "label": "ghost"}}')
    assert runlock.is_stale(runlock.read_lock())


def test_live_lock_cannot_expire_by_age(monkeypatch):
    with runlock.session_lock("live"):
        monkeypatch.setattr(runlock.LockInfo, "age_seconds", property(lambda self: 24 * 3600))
        with pytest.raises(runlock.SessionBusy), runlock.session_lock("intruder"):
            pytest.fail("a live lock was stolen just because it was old")

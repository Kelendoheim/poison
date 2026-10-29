from datetime import timedelta

import pytest
from test_scheduler import DAY, household, settings

from poison.browser.driver import SessionResult
from poison.runlock import SessionBusy, session_lock
from poison.safety import killswitch
from poison.scheduler import runner
from poison.scheduler.history import load_history
from poison.scheduler.plan import day_plan
from poison.store import Store


def test_runner_runs_due_plan_and_deduplicates_after_reopening(tmp_path, monkeypatch):
    home, config = household(), settings()
    due = day_plan(home, config, DAY)[0]
    calls = []

    def execute(plan, persona, profile, guard, opts):
        calls.append(plan)
        assert guard.session_allowed().allowed
        guard.record("session_start")
        guard.record("visit", url="https://example.com/garden")
        return SessionResult(plan, visited=["https://example.com/garden"], started=True)

    monkeypatch.setattr("poison.browser.driver.run_session", execute)
    path = tmp_path / "events.db"
    with Store.open(path) as store:
        outcome = runner.run_once(home, config, store, clock=lambda: due.start_at)
        assert outcome.ran and outcome.chosen == due
    with Store.open(path) as store:
        outcome = runner.run_once(
            home, config, store, clock=lambda: due.start_at + timedelta(minutes=1)
        )
        assert not outcome.ran and outcome.reason == "nothing_due"
        assert due.key in load_history(store, DAY.isoformat()).ran
    assert len(calls) == 1


def test_paused_slot_is_consumed_without_browser_or_profile(tmp_path, monkeypatch):
    home, config = household(), settings()
    due = day_plan(home, config, DAY)[0]

    def forbidden(*args, **kwargs):
        pytest.fail("paused runner opened a browser")

    monkeypatch.setattr("poison.browser.driver.run_session", forbidden)
    killswitch.pause("test")
    with Store.open() as store:
        outcome = runner.run_once(
            home, config, store, clock=lambda: due.start_at, profiles_base=tmp_path
        )
        assert outcome.reason == "paused" and not outcome.ran
        killswitch.resume()
        again = runner.run_once(home, config, store, clock=lambda: due.start_at)
        assert again.reason == "nothing_due"
        assert due.key in load_history(store, str(DAY)).blocked
    assert not (tmp_path / "profiles").exists()


def test_runner_obeys_install_lock():
    home, config = household(), settings()
    due = day_plan(home, config, DAY)[0]
    with session_lock("held"), Store.open() as store:
        with pytest.raises(SessionBusy):
            runner.run_once(home, config, store, clock=lambda: due.start_at)
        assert list(store.all_events()) == []


def test_runner_clips_plan_to_remaining_budget(monkeypatch):
    home, config = household(), settings(pages_per_day=3)
    due = day_plan(home, config, DAY)[0]

    def execute(plan, persona, profile, guard, opts):
        assert plan.pages == 1
        return SessionResult(plan, started=True)

    monkeypatch.setattr("poison.browser.driver.run_session", execute)
    with Store.open() as store:
        for _ in range(2):
            store.record({"event": "visit", "day": str(DAY)}, now=due.start_at)
        outcome = runner.run_once(home, config, store, clock=lambda: due.start_at)
        assert outcome.ran


def test_browser_failure_is_logged_and_not_retried(monkeypatch):
    home, config = household(), settings()
    due = day_plan(home, config, DAY)[0]

    def broken(*args, **kwargs):
        raise OSError("browser unavailable")

    monkeypatch.setattr("poison.browser.driver.run_session", broken)
    with Store.open() as store:
        outcome = runner.run_once(home, config, store, clock=lambda: due.start_at)
        assert outcome.reason == "execution_error"
        assert store.recent(1)[0]["event"] == "session_error"
        assert (
            runner.run_once(home, config, store, clock=lambda: due.start_at).reason == "nothing_due"
        )


def test_blend_configuration_does_not_silently_run_household_browser():
    home, config = household(), settings(mode="blend")
    with Store.open() as store:
        outcome = runner.run_once(home, config, store)
        assert outcome.reason == "unsupported_mode"
        assert list(store.all_events()) == []

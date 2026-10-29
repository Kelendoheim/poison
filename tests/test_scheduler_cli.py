import json

from test_scheduler import DAY, household, settings
from typer.testing import CliRunner

from poison.cli import app
from poison.config import save_settings
from poison.personas.storage import save_household
from poison.scheduler.plan import day_plan
from poison.scheduler.runner import RunOutcome
from poison.store import Store

cli = CliRunner()


def test_next_reads_requested_dates_history():
    home, config = household(), settings()
    save_household(home)
    save_settings(config)
    due = day_plan(home, config, DAY)[0]
    with Store.open() as store:
        store.record(
            {
                "event": "session_start",
                "persona": due.persona_id,
                "session": due.label,
                "day": str(DAY),
            },
            now=due.start_at,
        )
    result = cli.invoke(app, ["next", "--day", str(DAY)])
    assert result.exit_code == 0, result.output
    assert "ran" in result.output


def test_next_bad_date_is_a_usage_error_not_a_traceback():
    save_household(household())
    result = cli.invoke(app, ["next", "--day", "not-a-date"])
    assert result.exit_code == 2
    assert "YYYY-MM-DD" in result.output


def test_watch_reloads_user_settings_and_household_each_tick(monkeypatch):
    home = household()
    save_household(home)
    save_settings(settings())
    seen = []

    def execute(current, config, store, **kwargs):
        seen.append((current.seed, config.activity))
        return RunOutcome(reason="nothing_due")

    def sleep(seconds):
        if len(seen) == 1:
            save_settings(settings(activity="medium"))
            save_household(home.model_copy(update={"seed": 99}))
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr("poison.scheduler.runner.run_once", execute)
    monkeypatch.setattr("time.sleep", sleep)
    result = cli.invoke(app, ["run", "--watch"])
    assert result.exit_code == 0, result.output
    assert seen == [(home.seed, "low"), (99, "medium")]


def test_dry_run_never_launches_browser_or_records_event(monkeypatch):
    from datetime import datetime

    from poison.safety.guard import Guard

    home, config = household(), settings()
    due = day_plan(home, config, DAY)[0]
    save_household(home)
    save_settings(config)
    checked = []
    original_check = Guard.session_allowed

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return due.start_at.astimezone(tz)

    def eligibility(guard):
        checked.append(guard.session)
        return original_check(guard)

    def forbidden(*args, **kwargs):
        raise AssertionError("browser opened in dry run")

    monkeypatch.setattr("datetime.datetime", FrozenDatetime)
    monkeypatch.setattr(Guard, "session_allowed", eligibility)
    monkeypatch.setattr("poison.browser.driver.run_session", forbidden)
    result = cli.invoke(app, ["run", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert f"Would run {due.persona_name}" in result.output
    assert checked == [due.label]
    with Store.open() as store:
        assert list(store.all_events()) == []


def test_log_json_is_one_record_per_line():
    with Store.open() as store:
        store.record({"event": "visit", "url": "https://example.com/one"})
        store.record({"event": "visit", "url": "https://example.com/two"})
    result = cli.invoke(app, ["log", "--json"])
    assert result.exit_code == 0
    assert len([json.loads(line) for line in result.output.splitlines()]) == 2


def test_purge_never_deletes_profiles_held_by_a_running_session():
    from poison.personas.storage import data_dir
    from poison.runlock import session_lock
    from poison.safety.killswitch import is_paused

    profile = data_dir() / "profiles" / "p1"
    profile.mkdir(parents=True)
    with session_lock("active browser"):
        result = cli.invoke(app, ["stop", "--purge"])
        assert result.exit_code == 1
        assert profile.exists()
        assert is_paused()
    result = cli.invoke(app, ["stop", "--purge"])
    assert result.exit_code == 0 and not profile.exists()

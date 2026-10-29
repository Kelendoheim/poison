"""Manual CLI entrypoints must share the scheduler's household timezone."""

from datetime import UTC, date, datetime

from test_scheduler import household, settings
from typer.testing import CliRunner

from poison.browser.driver import SessionResult
from poison.cli import app
from poison.config import save_settings
from poison.personas.storage import save_household


class FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 11, 2, 0, 30, tzinfo=UTC).astimezone(tz)


class FrozenDate(date):
    @classmethod
    def today(cls):
        return cls(2026, 11, 2)


def test_manual_session_uses_household_date_and_guard_timezone(monkeypatch):
    home = household("America/New_York", today=date(2026, 11, 1))
    save_household(home)
    save_settings(settings())
    monkeypatch.setattr("datetime.datetime", FrozenDatetime)
    monkeypatch.setattr("poison.cli.date", FrozenDate)
    seen = []

    def execute(plan, persona, profile, guard, opts):
        seen.append((plan.day.isoformat(), getattr(guard.tz, "key", None)))
        return SessionResult(plan, aborted="paused")

    monkeypatch.setattr("poison.browser.driver.run_session", execute)
    result = CliRunner().invoke(app, ["session", home.personas[0].display_name])
    assert result.exit_code == 0, result.output
    assert seen == [("2026-11-01", "America/New_York")]


def test_status_uses_the_household_timezone(monkeypatch):
    home = household("America/New_York")
    save_household(home)
    import poison.safety.guard as safety

    original = safety.guard_for
    seen = []

    def capture(*args, **kwargs):
        guard = original(*args, **kwargs)
        seen.append(getattr(guard.tz, "key", None))
        return guard

    monkeypatch.setattr(safety, "guard_for", capture)
    result = CliRunner().invoke(app, ["status"])
    assert result.exit_code == 0, result.output
    assert seen == ["America/New_York"]
    assert "idle" in result.output

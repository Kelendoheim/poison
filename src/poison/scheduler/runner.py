"""Thin runner: a due plan is still only a proposal until the Guard permits it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from poison.behavior.planner import plan_session
from poison.browser.driver import DriverOptions, SessionResult
from poison.config import Settings
from poison.personas.schema import Household
from poison.personas.storage import data_dir
from poison.runlock import session_lock
from poison.safety.guard import guard_for
from poison.scheduler.history import load_history
from poison.scheduler.plan import PlannedSession, day_plan, due_now
from poison.store import Store


@dataclass(frozen=True)
class RunOutcome:
    chosen: PlannedSession | None = None
    result: SessionResult | None = None
    reason: str | None = None

    @property
    def ran(self) -> bool:
        return self.result is not None and self.result.started


def run_once(
    household: Household,
    settings: Settings,
    store: Store,
    *,
    clock: Callable[[], datetime] | None = None,
    opts: DriverOptions | None = None,
    profiles_base: Path | None = None,
) -> RunOutcome:
    from playwright.sync_api import Error as PlaywrightError

    from poison.browser.driver import profile_dir_for, run_session

    if settings.mode != "household":
        return RunOutcome(reason="unsupported_mode")
    clock = clock or (lambda: datetime.now(UTC))
    with session_lock("scheduled run"):
        moment = clock()
        if moment.tzinfo is None or moment.utcoffset() is None:
            raise ValueError("scheduler requires a timezone-aware clock")
        today = moment.astimezone(ZoneInfo(household.timezone)).date()
        proposals = day_plan(household, settings, today)
        chosen = due_now(proposals, moment, load_history(store, today.isoformat()))
        if chosen is None:
            return RunOutcome(reason="nothing_due")
        persona = household.find(chosen.persona_id)
        assert persona is not None  # chosen was derived from this immutable household
        guard = guard_for(store, settings, persona.id, chosen.label, household.timezone)
        guard.now = clock
        guard.deadline_epoch = chosen.expires_at.timestamp()
        # Claim before launch: a crash may lose this slot, but must never replay it.
        guard.record("schedule_attempt", scheduled_at=chosen.start_at.isoformat())
        verdict = guard.session_allowed()
        if not verdict.allowed:
            guard.record("session_blocked", reason=verdict.reason)
            return RunOutcome(chosen=chosen, reason=verdict.reason)
        cap = min(settings.budget.max_pages_per_session, guard.pages_remaining_today())
        plan = plan_session(persona, today, index=chosen.index, max_pages=cap)
        profile = profile_dir_for(profiles_base or data_dir(), persona)
        try:
            result = run_session(plan, persona, profile, guard, opts)
        except (PlaywrightError, OSError) as exc:
            guard.record("session_error", reason="execution_error", error=str(exc)[:200])
            return RunOutcome(chosen=chosen, reason="execution_error")
        return RunOutcome(chosen=chosen, result=result, reason=result.aborted)

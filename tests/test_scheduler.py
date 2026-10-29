"""Scheduler contract: deterministic, local-time aware, and never a backlog."""

from datetime import UTC, date, datetime, timedelta

import pytest

from poison.config import Limits, Settings
from poison.personas.generator import RuleBasedGenerator
from poison.personas.schema import Window
from poison.scheduler import plan as scheduler

DAY = date(2026, 11, 2)


def household(timezone="UTC", start=8, end=20, size=3, today=DAY):
    home = RuleBasedGenerator().household(size=size, seed=42, today=today, timezone=timezone)
    people = [
        p.model_copy(
            update={
                "habits": p.habits.model_copy(
                    update={"active_hours": {d: [Window(start=start, end=end)] for d in range(7)}}
                )
            }
        )
        for p in home.personas
    ]
    return home.model_copy(update={"personas": people})


def settings(**changes):
    return Settings(quiet_start_hour=0, quiet_end_hour=0, **changes)


def test_day_plan_is_deterministic_and_respects_household_limit():
    home = household()
    config = settings()
    first = scheduler.day_plan(home, config, DAY)
    assert first and first == scheduler.day_plan(home, config, DAY)
    assert len(first) <= config.budget.sessions_per_day
    assert len({s.key for s in first}) == len(first)
    assert all(s.day == DAY and 8 <= s.start_at.hour < 20 for s in first)
    assert list(first) == sorted(first, key=lambda s: s.start_at.timestamp())
    assert all(s.start_at < s.expires_at for s in first)


def test_filters_retired_personas_quiet_hours_and_close_proposals():
    home = household(size=4)
    retired = home.personas[0].model_copy(update={"retire_at": DAY})
    home = home.model_copy(update={"personas": [retired, *home.personas[1:]]})
    config = Settings(activity="high", quiet_start_hour=12, quiet_end_hour=16)
    for offset in range(14):
        day = DAY + timedelta(days=offset)
        plan = scheduler.day_plan(home, config, day)
        assert all(s.persona_id != str(retired.id) for s in plan)
        assert all(not config.in_quiet_hours(s.start_at) for s in plan)
        assert all(
            b.start_at.timestamp() - a.start_at.timestamp() >= 45 * 60
            for a, b in zip(plan, plan[1:])
        )
        assert all(s.expires_at.hour <= 12 if s.start_at.hour < 12 else True for s in plan)


def test_no_proposals_when_all_personas_are_inactive():
    home = household()
    assert scheduler.day_plan(home, settings(), DAY - timedelta(days=1)) == ()


def test_dst_spring_gap_is_not_scheduled():
    day = date(2027, 3, 14)
    home = household("America/New_York", start=2, end=3, today=day)
    assert scheduler.day_plan(home, settings(), day) == ()


def test_dst_fall_back_uses_one_fold_and_real_elapsed_time():
    day = date(2026, 11, 1)
    home = household("America/New_York", start=1, end=2, today=day)
    config = settings(limits=Limits(min_session_gap_minutes=0))
    plan = scheduler.day_plan(home, config, day)
    assert plan
    for s in plan:
        assert s.start_at.fold == 0
        assert s.start_at.astimezone(UTC).astimezone(s.start_at.tzinfo) == s.start_at
        assert 0 < s.expires_at.timestamp() - s.start_at.timestamp() <= 90 * 60


def test_zero_grace_still_allows_the_planned_minute():
    home = household()
    plan = scheduler.day_plan(home, settings(limits=Limits(catch_up_grace_minutes=0)), DAY)
    assert plan and all(s.expires_at.timestamp() > s.start_at.timestamp() for s in plan)


def slot(hour=10, minute=0, index=0):
    start = datetime(2026, 11, 2, hour, minute, tzinfo=UTC)
    return scheduler.PlannedSession("p1", "Quinn", DAY, index, start, start + timedelta(minutes=90))


def test_due_now_selects_a_current_unhandled_slot():
    candidate = slot()
    assert scheduler.due_now((candidate,), candidate.start_at, scheduler.History()) == candidate


@pytest.mark.parametrize("state", ["ran", "blocked"])
def test_terminal_slots_are_never_replayed(state):
    candidate = slot()
    history = scheduler.History(**{state: frozenset({candidate.key})})
    assert scheduler.due_now((candidate,), candidate.start_at, history) is None


def test_only_latest_elapsed_proposal_can_run_never_an_older_backlog():
    older, latest = slot(10, index=0), slot(10, 45, index=1)
    now = latest.start_at + timedelta(minutes=1)
    assert scheduler.due_now((older, latest), now, scheduler.History()) == latest
    # Once latest is handled, an older overlapping grace window cannot revive.
    history = scheduler.History(ran=frozenset({latest.key}))
    assert scheduler.due_now((older, latest), now, history) is None


def test_previous_scheduled_attempt_suppresses_all_preexisting_proposals():
    candidate = slot()
    history = scheduler.History(last_scheduled_epoch=candidate.start_at.timestamp() + 1)
    assert (
        scheduler.due_now((candidate,), candidate.start_at + timedelta(minutes=1), history) is None
    )


def test_due_window_is_half_open_and_rejects_naive_clocks():
    candidate = slot()
    assert scheduler.due_now((candidate,), candidate.expires_at, scheduler.History()) is None
    assert (
        scheduler.due_now(
            (candidate,), candidate.start_at - timedelta(seconds=1), scheduler.History()
        )
        is None
    )
    with pytest.raises(ValueError, match="aware"):
        scheduler.due_now((candidate,), datetime(2026, 11, 2, 10), scheduler.History())


def test_preview_agrees_with_selection_and_distinguishes_blocked_slots():
    early, latest, later = slot(10), slot(10, 45, 1), slot(15, index=2)
    now = latest.start_at + timedelta(minutes=1)
    history = scheduler.History(blocked=frozenset({early.key}))
    assert scheduler.describe((early, latest, later), now, history) == [
        (early, "blocked"),
        (latest, "due now"),
        (later, "later"),
    ]
    assert scheduler.describe(
        (early, latest), now, scheduler.History(ran=frozenset({latest.key}))
    ) == [(early, "missed"), (latest, "ran")]

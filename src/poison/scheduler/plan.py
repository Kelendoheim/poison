"""Pure, deterministic scheduling; no database or browser dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from random import Random
from zoneinfo import ZoneInfo

from poison.config import Settings
from poison.personas.lifecycle import is_active
from poison.personas.schema import Household


@dataclass(frozen=True)
class PlannedSession:
    persona_id: str
    persona_name: str
    day: date
    index: int
    start_at: datetime
    expires_at: datetime

    @property
    def label(self) -> str:
        return f"{self.day}#{self.index}"

    @property
    def key(self) -> tuple[str, str]:
        return self.persona_id, self.label


@dataclass(frozen=True)
class History:
    ran: frozenset[tuple[str, str]] = frozenset()
    blocked: frozenset[tuple[str, str]] = frozenset()
    last_scheduled_epoch: float | None = None


def day_plan(household: Household, settings: Settings, day: date) -> tuple[PlannedSession, ...]:
    tz = ZoneInfo(household.timezone)
    order = sorted(
        (
            p
            for p in household.personas
            if is_active(p, day) and p.habits.active_hours[day.weekday()]
        ),
        key=lambda p: (p.seed, str(p.id)),
    )
    Random(f"{household.seed}:{day}:order").shuffle(order)
    counts: dict[str, int] = {}
    proposals = []
    for slot in range(settings.budget.sessions_per_day):
        if not order:
            break
        persona = order[slot % len(order)]
        pid = str(persona.id)
        index = counts.get(pid, 0)
        counts[pid] = index + 1
        windows = persona.habits.active_hours[day.weekday()]
        minutes = [(w, m) for w in windows for m in range(w.start * 60, w.end * 60)]
        if not minutes:
            continue
        window, minute = Random(f"{persona.seed}:{day}:start:{index}").choice(minutes)
        start = datetime.combine(day, time(minute // 60, minute % 60), tzinfo=tz)
        # fold=0 chooses the first occurrence in autumn. A UTC round trip
        # rejects imaginary wall times during the spring-forward gap.
        if start.astimezone(UTC).astimezone(tz) != start:
            continue
        end = datetime.combine(day, time(), tzinfo=tz) + timedelta(hours=window.end)
        if settings.in_quiet_hours(start):
            continue
        grace = max(1, settings.limits.catch_up_grace_minutes) * 60
        expiry_epoch = min(end.timestamp(), start.timestamp() + grace)
        if settings.quiet_start_hour != settings.quiet_end_hour:
            quiet = datetime.combine(day, time(settings.quiet_start_hour), tzinfo=tz)
            if quiet.timestamp() > start.timestamp():
                expiry_epoch = min(expiry_epoch, quiet.timestamp())
        expiry = datetime.fromtimestamp(expiry_epoch, tz)
        proposals.append(PlannedSession(pid, persona.display_name, day, index, start, expiry))
    kept: list[PlannedSession] = []
    gap = settings.limits.min_session_gap_minutes * 60
    for proposal in sorted(proposals, key=lambda s: s.start_at.timestamp()):
        if kept and proposal.start_at.timestamp() - kept[-1].start_at.timestamp() < gap:
            continue
        kept.append(proposal)
    return tuple(kept)


def due_now(
    plan: tuple[PlannedSession, ...],
    now: datetime,
    history: History,
) -> PlannedSession | None:
    """Only the latest elapsed proposal may run; older slots cannot resurface.

    The watermark also survives changes to settings that regenerate the plan.
    A blocked/failed scheduled attempt is consumed, not retried in a loop.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("scheduler requires a timezone-aware clock")
    epoch = now.timestamp()
    past = [s for s in plan if s.start_at.timestamp() <= epoch]
    if not past:
        return None
    latest = max(past, key=lambda s: (s.start_at.timestamp(), s.key))
    if latest.key in history.ran | history.blocked:
        return None
    if (
        history.last_scheduled_epoch is not None
        and latest.start_at.timestamp() <= history.last_scheduled_epoch
    ):
        return None
    return latest if epoch < latest.expires_at.timestamp() else None


def describe(
    plan: tuple[PlannedSession, ...],
    now: datetime,
    history: History,
) -> list[tuple[PlannedSession, str]]:
    """Annotate proposals without implying that a blocked slot actually ran."""
    due = due_now(plan, now, history)
    annotated = []
    for session in plan:
        if session.key in history.ran:
            state = "ran"
        elif session.key in history.blocked:
            state = "blocked"
        elif session == due:
            state = "due now"
        elif session.start_at.timestamp() > now.timestamp():
            state = "later"
        else:
            state = "missed"
        annotated.append((session, state))
    return annotated

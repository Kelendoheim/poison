"""The Guard: one gate for every rule that can stop a navigation (ADR-003).

The driver does not know the rules, only the verdicts. Each answer is a
`Decision`; `fatal` ends the session, anything else just skips a URL. Blend mode
(Milestone 4) asks the same Guard over native messaging, so the two executors
cannot drift apart in their safety behavior, and a new rule is one method and
one test rather than a change to the browser loop.

Order matters: the cheap, absolute rules (paused, back-off, budget) come before
the per-URL ones (denylist, rate limit, robots), so a stopped Poison never
fetches anything, not even robots.txt.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, tzinfo
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from poison.config import Settings
from poison.safety import killswitch
from poison.safety.challenge import looks_like_challenge
from poison.safety.denylist import DEFAULT_DENYLIST, Denylist
from poison.safety.limits import RateLimiter
from poison.safety.robots import Fetcher, RobotsPolicy
from poison.store import Store


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str | None = None
    fatal: bool = False

    def __bool__(self) -> bool:
        return self.allowed


ALLOW = Decision(True)


def _skip(reason: str) -> Decision:
    return Decision(False, reason)


def _stop(reason: str) -> Decision:
    return Decision(False, reason, fatal=True)


@dataclass
class Guard:
    """Safety verdicts for one session, backed by the event log."""

    store: Store
    settings: Settings
    persona_id: str | None = None
    session: str | None = None
    denylist: Denylist = DEFAULT_DENYLIST
    robots: RobotsPolicy | None = None
    now: Callable[[], datetime] = _utc_now
    enforce_schedule: bool = True
    tz: tzinfo | None = None  # household civil day and quiet hours; None = machine local
    deadline_epoch: float | None = None  # exclusive active-window/grace boundary
    _limiter: RateLimiter = field(init=False)

    def __post_init__(self) -> None:
        self._limiter = RateLimiter(self.store, self.settings.limits)

    # --- wiring --------------------------------------------------------
    def use_fetcher(self, fetch: Fetcher) -> None:
        """Give robots.txt a way to be fetched (the persona's own browser context)."""
        self.robots = RobotsPolicy(fetch)

    def record(self, event: str, **fields: Any) -> dict[str, Any]:
        moment = self.now()
        return self.store.record(
            {
                "event": event,
                "persona": self.persona_id,
                "session": self.session,
                **fields,
                "day": moment.astimezone(self.tz).date().isoformat(),
            },
            now=moment,
        )

    # --- budget ---------------------------------------------------------
    def pages_today(self) -> int:
        return self.store.count_today(
            "visit", day=self.now().astimezone(self.tz).date().isoformat()
        )

    def pages_remaining_today(self) -> int:
        return max(0, self.settings.budget.pages_per_day - self.pages_today())

    def sessions_today(self) -> int:
        return self.store.sessions_today(day=self.now().astimezone(self.tz).date().isoformat())

    # --- verdicts --------------------------------------------------------
    def session_allowed(self) -> Decision:
        """May a session start at all? Checked before any browser is launched."""
        paused = killswitch.pause_state()
        if paused is not None:
            return _stop("paused")
        back_off = self._challenge_back_off()
        if back_off is not None:
            return back_off
        budget = self.settings.budget
        if self.pages_remaining_today() <= 0:
            return _stop("daily_page_budget")
        if self.sessions_today() >= budget.sessions_per_day:
            return _stop("daily_session_budget")
        if not self.enforce_schedule:
            # A session the user asked for by hand: timing rules (quiet hours,
            # spacing) are about looking plausible while unattended. Budgets,
            # pause, back-off, and rate limits still apply above and below.
            return ALLOW
        if self.settings.in_quiet_hours(self.now().astimezone(self.tz)):
            return _stop("quiet_hours")
        gap = self.settings.limits.min_session_gap_minutes * 60
        if gap:
            since = self.store.seconds_since("session_start", now=self.now())
            if since is not None and since < gap:
                return _stop("session_gap")
        return ALLOW

    def before_navigate(self, url: str, entering: bool = True) -> Decision:
        """May this URL be opened now?"""
        stopped = self._absolute_navigation_checks()
        if stopped is not None:
            return stopped
        if self.denylist.mentions_denied(url):
            return _skip("denied_url")
        limited = self._limiter.check(url, now=self.now(), entering=entering, tz=self.tz)
        if limited:
            return _skip(limited)
        if self.robots is not None:
            robots_allowed = self.robots.allowed(url)
            # Robots I/O may cross a safety boundary, even when it denies the URL.
            stopped = self._absolute_navigation_checks()
            if stopped is not None:
                return stopped
            if not robots_allowed:
                return _skip("robots")
        return ALLOW

    def after_navigate(self, url: str, title: str, text: str, status: int | None) -> Decision:
        """Was what just loaded acceptable? A challenge stops the session."""
        if looks_like_challenge(title, text, status):
            self.record("challenge", url=url, status=status)
            return _stop("challenge")
        if self.denylist.mentions_denied(title):
            return _skip("denied_title")
        return ALLOW

    def link_allowed(self, url: str) -> bool:
        """Filter for the link chooser: on-site hops, so not a fresh arrival."""
        return self.before_navigate(url, entering=False).allowed

    # --- internals --------------------------------------------------------
    def _absolute_navigation_checks(self) -> Decision | None:
        if killswitch.is_paused():
            return _stop("paused")
        back_off = self._challenge_back_off()
        if back_off is not None:
            return back_off
        if self.pages_remaining_today() <= 0:
            return _stop("daily_page_budget")
        if self.enforce_schedule and self.settings.in_quiet_hours(self.now().astimezone(self.tz)):
            return _stop("quiet_hours")
        if self.deadline_epoch is not None and self.now().timestamp() >= self.deadline_epoch:
            return _stop("window_closed")
        return None

    def _challenge_back_off(self) -> Decision | None:
        hours = self.settings.limits.challenge_cooldown_hours
        if not hours:
            return None
        since = self.store.seconds_since("challenge", now=self.now())
        if since is not None and since < hours * 3600:
            return _stop("challenge_cooldown")
        return None


def guard_for(
    store: Store,
    settings: Settings,
    persona_id: UUID | str | None = None,
    session: str | None = None,
    timezone: str | None = None,
) -> Guard:
    return Guard(
        store=store,
        settings=settings,
        persona_id=str(persona_id) if persona_id else None,
        session=session,
        tz=ZoneInfo(timezone) if timezone else None,
    )

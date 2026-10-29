"""Per-domain rate limits, derived from the event log.

Two rules, both about not behaving like a crawler:

- cooldown: do not *return* to a domain for N minutes. This governs session
  entry points only. Inside one session the link chooser stays on-site by
  design, so a cooldown applied to every hop would end every session after one
  page; within-session reading is bounded instead by the per-domain daily cap
  and the session's own page budget.
- daily cap: never exceed N pages on one domain in a day, wherever they came
  from.

Both are queries over recorded visits, so restarts and crashes cannot reset them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, tzinfo

from poison.config import Limits
from poison.store import Store
from poison.urls import site_of_url


@dataclass(frozen=True)
class RateLimiter:
    store: Store
    limits: Limits

    def check(
        self,
        url: str,
        now: datetime | None = None,
        entering: bool = True,
        tz: tzinfo | None = None,
    ) -> str | None:
        """Return a reason to skip this URL, or None if it may be visited.

        `entering` marks a fresh arrival at a domain (session start or a jump to
        another site), which is what the cooldown is about. `tz` selects the
        household's civil day; None preserves host-local daily accounting.
        """
        moment = (now or datetime.now(UTC)).astimezone(UTC)
        domain = site_of_url(url)
        if not domain:
            return "no_domain"
        seen_today = self.store.count_today(
            "visit", day=moment.astimezone(tz).date().isoformat(), domain=domain
        )
        if seen_today >= self.limits.domain_pages_per_day:
            return "domain_daily_cap"
        cooldown = self.limits.domain_cooldown_minutes * 60
        if entering and cooldown:
            since = self.store.seconds_since("visit", now=moment, domain=domain)
            if since is not None and since < cooldown:
                return "domain_cooldown"
        return None

    def allows(
        self,
        url: str,
        now: datetime | None = None,
        entering: bool = True,
        tz: tzinfo | None = None,
    ) -> bool:
        return self.check(url, now, entering, tz=tz) is None

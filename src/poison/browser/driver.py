"""Playwright driver: run one paced session for one persona in its own profile.

The driver decides *how* to browse (pacing, scrolling, which link looks like an
article). It does not decide *whether* to browse: every navigation is cleared by
the Guard, which owns pause state, budgets, rate limits, robots, the denylist,
and challenge back-off.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from random import Random
from typing import Any, Literal

from poison.behavior.planner import SessionPlan
from poison.browser.links import choose_link
from poison.personas.schema import Persona
from poison.safety.guard import Guard

BrowserName = Literal["chrome", "msedge", "chromium"]

_LINKS_JS = (
    "els => els.slice(0, 500)"
    ".map(a => [a.href, (a.innerText || a.title || '').trim().slice(0, 140)])"
)
_TEXT_JS = "() => document.body ? document.body.innerText.slice(0, 5000) : ''"


@dataclass
class DriverOptions:
    browser: BrowserName = "chrome"
    headless: bool = False
    time_scale: float = 1.0  # < 1 only for development and tests
    nav_timeout_ms: int = 30_000


@dataclass
class SessionResult:
    plan: SessionPlan
    visited: list[str] = field(default_factory=list)
    aborted: str | None = None
    started: bool = False  # False means the Guard refused before any browser opened


def profile_dir_for(base: Path, persona: Persona) -> Path:
    path = base / "profiles" / str(persona.id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _launch_kwargs(persona: Persona, profile: Path, opts: DriverOptions) -> dict[str, Any]:
    w, h = persona.device.viewport_width, persona.device.viewport_height
    kwargs: dict[str, Any] = {
        "user_data_dir": str(profile),
        "headless": opts.headless,
        "locale": persona.demographics.locale,
        "timezone_id": persona.demographics.timezone,
        # Do not advertise automation; the UA itself is never spoofed.
        "ignore_default_args": ["--enable-automation"],
        "args": ["--disable-blink-features=AutomationControlled"],
    }
    if opts.headless:
        kwargs["viewport"] = {"width": w, "height": h}
    else:
        # A real window of that size, instead of an emulated viewport inside another window.
        kwargs["no_viewport"] = True
        kwargs["args"].append(f"--window-size={w},{h}")
    if opts.browser != "chromium":
        kwargs["channel"] = opts.browser
    return kwargs


def _read_like_a_person(page: Any, seconds: float, rng: Random, opts: DriverOptions) -> None:
    """Scroll and pause for roughly `seconds` of reading."""
    remaining = seconds * opts.time_scale
    while remaining > 0:
        pause = min(remaining, rng.uniform(1.5, 5.0) * opts.time_scale)
        page.wait_for_timeout(int(pause * 1000))
        remaining -= pause
        delta = rng.randint(250, 900) if rng.random() > 0.12 else -rng.randint(150, 400)
        try:
            page.mouse.move(rng.randint(80, 900), rng.randint(80, 600), steps=rng.randint(4, 12))
            page.mouse.wheel(0, delta)
        except Exception:
            return


def run_session(
    plan: SessionPlan,
    persona: Persona,
    profile: Path,
    guard: Guard,
    opts: DriverOptions | None = None,
) -> SessionResult:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    opts = opts or DriverOptions()
    result = SessionResult(plan=plan)
    rng = Random(plan.seed)

    gate = guard.session_allowed()
    if not gate.allowed:
        guard.record("session_blocked", reason=gate.reason, topic=plan.topic)
        result.aborted = gate.reason
        return result

    guard.record("session_start", topic=plan.topic, pages=plan.pages)
    result.started = True
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(**_launch_kwargs(persona, profile, opts))
        try:
            ctx.set_default_navigation_timeout(opts.nav_timeout_ms)
            page = ctx.pages[0] if ctx.pages else ctx.new_page()

            def fetch(url: str) -> tuple[int, str]:
                try:
                    r = ctx.request.get(url, timeout=10_000)
                    return r.status, r.text() if r.ok else ""
                except PlaywrightError:
                    return 0, ""

            guard.use_fetcher(fetch)
            queue = [plan.start_url, *plan.fallback_urls]
            url: str | None = None
            referer: str | None = None
            entering = True
            visited: set[str] = set()

            for step, dwell in enumerate(plan.dwell_seconds):
                if url is None:
                    if not queue:
                        break
                    url, referer, entering = queue.pop(0), None, True

                verdict = guard.before_navigate(url, entering=entering)
                if not verdict.allowed:
                    guard.record("skip", url=url, reason=verdict.reason, step=step)
                    if verdict.fatal:
                        result.aborted = verdict.reason
                        break
                    url = None
                    continue

                try:
                    response = page.goto(url, referer=referer, wait_until="domcontentloaded")
                except PlaywrightError as exc:
                    guard.record("error", url=url, error=str(exc)[:200], step=step)
                    url = None
                    continue

                status = response.status if response else None
                title = page.title()
                text = page.evaluate(_TEXT_JS)
                verdict = guard.after_navigate(page.url, title, text, status)
                if not verdict.allowed:
                    if verdict.fatal:
                        result.aborted = verdict.reason
                        break
                    guard.record("skip", url=page.url, reason=verdict.reason, step=step)
                    url = None
                    continue

                _read_like_a_person(page, dwell, rng, opts)
                visited.add(page.url)
                result.visited.append(page.url)
                guard.record(
                    "visit",
                    url=page.url,
                    step=step,
                    title=title[:200],
                    status=status,
                    dwell=dwell,
                )
                links = page.eval_on_selector_all("a[href]", _LINKS_JS)
                referer = page.url
                url = choose_link(
                    links, page.url, plan.keywords, visited, rng, guard.denylist, guard.link_allowed
                )
                entering = False
        finally:
            ctx.close()

    guard.record("session_end", visited=len(result.visited), aborted=result.aborted)
    return result

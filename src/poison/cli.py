"""Poison command-line interface."""

from __future__ import annotations

from datetime import date

import typer
from rich.console import Console
from rich.table import Table

from poison import __version__
from poison.personas.drift import interests_on
from poison.personas.generator import RuleBasedGenerator
from poison.personas.lifecycle import is_active, rotate
from poison.personas.storage import household_path, load_household, save_household
from poison.personas.taxonomy import BUILTIN_TAXONOMY

app = typer.Typer(help="Poison: imaginary roommates for your data profile.", no_args_is_help=True)
console = Console()
LABELS = {t.id: t.label for t in BUILTIN_TAXONOMY}

# Guard verdicts, in plain language.
_REASONS = {
    "paused": "Poison is paused",
    "quiet_hours": "it is quiet hours",
    "session_gap": "the last session was too recent",
    "daily_page_budget": "today's page budget is spent",
    "daily_session_budget": "today's session budget is spent",
    "challenge_cooldown": "backing off after a recent bot challenge",
    "challenge": "a bot challenge appeared",
    "domain_cooldown": "that site was visited too recently",
    "domain_daily_cap": "that site has had enough visits today",
    "denied_url": "the URL touches a denylisted topic",
    "denied_title": "the page title touches a denylisted topic",
    "robots": "robots.txt disallows it",
}


def _why(reason: str | None) -> str:
    """Plain-language form of a Guard verdict."""
    if not reason:
        return ""
    return _REASONS.get(reason, reason)


def _detect_timezone() -> str:
    try:
        from tzlocal import get_localzone_name

        return get_localzone_name() or "UTC"
    except Exception:
        return "UTC"


def _require_household():
    household = load_household()
    if household is None:
        console.print("No household yet. Run [bold]poison init[/bold] first.")
        raise typer.Exit(1)
    return household


@app.command()
def version() -> None:
    """Show the Poison version."""
    console.print(__version__)


@app.command()
def init(
    size: int = typer.Option(3, min=1, max=4, help="Number of housemates (1-4)."),
    seed: int | None = typer.Option(None, help="Seed for a reproducible household."),
    timezone: str | None = typer.Option(None, help="IANA timezone; defaults to this machine."),
    locale: str = typer.Option("en-US", help="Household locale."),
    force: bool = typer.Option(False, "--force", help="Replace an existing household."),
) -> None:
    """Create a new household of personas."""
    if load_household() is not None and not force:
        console.print("A household already exists. Use --force to replace it.")
        raise typer.Exit(1)
    household = RuleBasedGenerator().household(
        size=size, seed=seed, timezone=timezone or _detect_timezone(), locale=locale
    )
    path = save_household(household)
    console.print(f"Created a household of {size} in {path}")
    personas(today=None)


@app.command()
def personas(
    today: str | None = typer.Option(None, help="Show state as of YYYY-MM-DD."),
) -> None:
    """List housemates and what they are into today."""
    household = _require_household()
    day = date.fromisoformat(today) if today else date.today()
    table = Table(title=f"Household ({household.timezone}) on {day}")
    for col in ("Name", "Age", "Rhythm", "Top interests today", "Status"):
        table.add_column(col)
    for p in household.personas:
        current = sorted(interests_on(p, day), key=lambda i: i.weight, reverse=True)[:3]
        tops = ", ".join(f"{LABELS.get(i.topic, i.topic)} {i.weight:.0%}" for i in current)
        status = (
            f"retires in {(p.retire_at - day).days}d" if is_active(p, day) else "[red]retired[/red]"
        )
        table.add_row(p.display_name, p.demographics.age_band, p.habits.archetype, tops, status)
    console.print(table)


@app.command()
def show(name: str = typer.Argument(..., help="Persona name or id prefix.")) -> None:
    """Print one persona as JSON."""
    persona = _require_household().find(name)
    if persona is None:
        console.print(f"No persona matching {name!r}.")
        raise typer.Exit(1)
    console.print_json(persona.model_dump_json())


@app.command(name="rotate")
def rotate_cmd(
    today: str | None = typer.Option(None, help="Rotate as of YYYY-MM-DD."),
) -> None:
    """Replace retired housemates with new ones."""
    household = _require_household()
    day = date.fromisoformat(today) if today else date.today()
    updated, retired = rotate(household, day)
    if not retired:
        console.print("Nobody is due to retire.")
        return
    save_household(updated)
    for old in retired:
        console.print(f"{old.display_name} moved out.")
    personas(today=day.isoformat())


@app.command()
def session(
    name: str = typer.Argument(..., help="Persona name or id prefix."),
    pages: int | None = typer.Option(None, min=1, max=15, help="Cap pages for this session."),
    browser: str | None = typer.Option(None, help="chrome | msedge | chromium (bundled)."),
    headless: bool = typer.Option(False, "--headless", help="Run without a window."),
    fast: bool = typer.Option(False, "--fast", help="Dev only: 10x faster reading."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the plan; open no browser."),
    index: int = typer.Option(0, min=0, help="Session number for today (varies the plan)."),
) -> None:
    """Run one paced browsing session now.

    The daily page budget, per-domain limits, pause switch, and challenge
    back-off still apply; quiet hours and session spacing do not, because you
    asked for this one by hand.
    """
    from poison.behavior.planner import plan_session
    from poison.config import load_settings
    from poison.personas.storage import data_dir
    from poison.runlock import SessionBusy, session_lock
    from poison.safety.guard import guard_for
    from poison.store import Store

    settings = load_settings()
    browser = browser or settings.browser
    if browser not in ("chrome", "msedge", "chromium"):
        console.print("--browser must be chrome, msedge, or chromium")
        raise typer.Exit(2)
    persona = _require_household().find(name)
    if persona is None:
        console.print(f"No persona matching {name!r}.")
        raise typer.Exit(1)

    budget = settings.budget
    cap = min(pages or budget.max_pages_per_session, budget.max_pages_per_session)
    plan = plan_session(persona, date.today(), index=index, max_pages=cap)
    label = LABELS.get(plan.topic, plan.topic)
    console.print(
        f"{persona.display_name} is in the mood for [bold]{label}[/bold]: "
        f"{plan.pages} pages, ~{plan.planned_seconds / 60:.1f} min, starting at {plan.start_url}"
    )
    if dry_run:
        console.print_json(plan.model_dump_json())
        return

    from poison.browser.driver import DriverOptions, profile_dir_for, run_session

    opts = DriverOptions(
        browser=browser, headless=headless or settings.headless, time_scale=0.1 if fast else 1.0
    )
    try:
        with session_lock(f"session {persona.display_name}"), Store.open() as store:
            guard = guard_for(store, settings, persona.id, f"{plan.day}#{plan.index}")
            guard.enforce_schedule = False
            result = run_session(plan, persona, profile_dir_for(data_dir(), persona), guard, opts)
    except SessionBusy as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        raise typer.Exit(1) from exc

    for url in result.visited:
        console.print(f"  visited {url}")
    if not result.started:
        console.print(f"[yellow]Nothing ran: {_why(result.aborted)}[/yellow]")
    elif result.aborted:
        console.print(
            f"[yellow]Stopped early: {_why(result.aborted)}. Backing off is deliberate.[/yellow]"
        )


@app.command()
def pause(
    reason: str = typer.Option("paused by the user", help="Why, for the log and for status."),
) -> None:
    """Stop all Poison activity. Takes effect within one page of a running session."""
    from poison.safety.killswitch import pause as do_pause

    state = do_pause(reason)
    console.print(f"Paused at {state.since}: {state.reason}")
    console.print("Resume with [bold]poison resume[/bold].")


@app.command()
def resume() -> None:
    """Let Poison run again."""
    from poison.safety.killswitch import resume as do_resume

    console.print("Resumed." if do_resume() else "Poison was not paused.")


@app.command()
def stop(
    purge: bool = typer.Option(False, "--purge", help="Also delete persona browser profiles."),
) -> None:
    """Panic button: pause, and optionally erase every persona browser profile."""
    import shutil

    from poison.personas.storage import data_dir
    from poison.safety.killswitch import pause as do_pause

    do_pause("stopped by the user")
    console.print("Paused.")
    if purge:
        profiles = data_dir() / "profiles"
        if profiles.exists():
            shutil.rmtree(profiles)
            console.print(f"Deleted {profiles}")
        else:
            console.print("No persona profiles to delete.")


@app.command()
def status() -> None:
    """What Poison is doing, what it has spent today, and why it might be idle."""
    from poison.config import load_settings
    from poison.runlock import read_lock
    from poison.safety.guard import guard_for
    from poison.safety.killswitch import pause_state
    from poison.store import Store, local_day

    settings = load_settings()
    budget = settings.budget
    with Store.open() as store:
        guard = guard_for(store, settings)
        verdict = guard.session_allowed()
        pages, sessions = guard.pages_today(), guard.sessions_today()
        challenge_age = store.seconds_since("challenge")
        last_visit = store.recent(1, event="visit")

    paused = pause_state()
    running = read_lock()
    table = Table(title=f"Poison status ({local_day()})", show_header=False)
    table.add_column("field")
    table.add_column("value")
    table.add_row("Mode", f"{settings.mode}, activity {settings.activity}")
    table.add_row("State", "[red]paused[/red]" if paused else "running")
    if paused:
        table.add_row("Paused because", f"{paused.reason} (since {paused.since})")
    if running:
        table.add_row("Session in flight", f"{running.label} (pid {running.pid})")
    table.add_row("Pages today", f"{pages} / {budget.pages_per_day}")
    table.add_row("Sessions today", f"{sessions} / {budget.sessions_per_day}")
    table.add_row(
        "Quiet hours", f"{settings.quiet_start_hour:02d}:00-{settings.quiet_end_hour:02d}:00"
    )
    if challenge_age is not None:
        table.add_row("Last bot challenge", f"{challenge_age / 3600:.1f}h ago")
    if last_visit:
        table.add_row("Last page", f"{last_visit[0].get('domain', '?')} at {last_visit[0]['ts']}")
    table.add_row(
        "Right now",
        "a session may start" if verdict.allowed else _why(verdict.reason),
    )
    console.print(table)


@app.command(name="log")
def log_cmd(
    limit: int = typer.Option(20, min=1, max=500, help="How many events."),
    event: str | None = typer.Option(None, help="Filter by event type, e.g. visit."),
    as_json: bool = typer.Option(False, "--json", help="JSON Lines, for scripts and the harness."),
) -> None:
    """Show recent activity from the local event log."""
    import json

    from poison.store import Store

    with Store.open() as store:
        events = store.recent(limit, event=event)
    if as_json:
        for item in reversed(events):
            console.print_json(json.dumps(item, default=str))
        return
    if not events:
        console.print("Nothing logged yet.")
        return
    table = Table(title="Recent activity")
    for col in ("When", "Event", "Who", "Where", "Detail"):
        table.add_column(col)
    for item in reversed(events):
        detail = item.get("reason") or item.get("title") or item.get("topic") or ""
        table.add_row(
            str(item.get("ts", ""))[:19],
            str(item.get("event", "")),
            str(item.get("persona", ""))[:8],
            str(item.get("domain", "")),
            _why(str(detail))[:60],
        )
    console.print(table)


@app.command(name="config")
def config_cmd(
    activity: str | None = typer.Option(None, help="low | medium | high."),
    mode: str | None = typer.Option(None, help="household | blend."),
    browser: str | None = typer.Option(None, help="chrome | msedge | chromium."),
    quiet_start_hour: int | None = typer.Option(None, min=0, max=23, help="Quiet hours start."),
    quiet_end_hour: int | None = typer.Option(None, min=0, max=23, help="Quiet hours end."),
    domain_cooldown_minutes: int | None = typer.Option(None, min=0, help="Wait before returning."),
    min_session_gap_minutes: int | None = typer.Option(None, min=0, help="Space out sessions."),
) -> None:
    """Show settings, or change them. With no options, prints the current config."""
    from poison.config import config_path, load_settings, update_settings

    changes = {
        "activity": activity,
        "mode": mode,
        "browser": browser,
        "quiet_start_hour": quiet_start_hour,
        "quiet_end_hour": quiet_end_hour,
        "domain_cooldown_minutes": domain_cooldown_minutes,
        "min_session_gap_minutes": min_session_gap_minutes,
    }
    if any(v is not None for v in changes.values()):
        try:
            settings = update_settings(**changes)
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(2) from exc
        console.print(f"Saved {config_path()}")
    else:
        settings = load_settings()
    console.print_json(settings.model_dump_json(indent=2))
    b = settings.budget
    console.print(
        f"Budget for '{settings.activity}': {b.pages_per_day} pages/day, "
        f"{b.sessions_per_day} sessions/day, up to {b.max_pages_per_session} pages each."
    )


@app.command()
def where() -> None:
    """Show where Poison stores its data."""
    from poison.config import config_path
    from poison.personas.storage import data_dir
    from poison.store import db_path

    console.print(f"Data:      {data_dir()}")
    console.print(f"Household: {household_path()}")
    console.print(f"Settings:  {config_path()}")
    console.print(f"Event log: {db_path()}")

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
    browser: str = typer.Option("chrome", help="chrome | msedge | chromium (bundled)."),
    headless: bool = typer.Option(False, "--headless", help="Run without a window."),
    fast: bool = typer.Option(False, "--fast", help="Dev only: 10x faster reading."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the plan; open no browser."),
    index: int = typer.Option(0, min=0, help="Session number for today (varies the plan)."),
) -> None:
    """Run one paced browsing session for one persona."""
    from poison import logbook
    from poison.behavior.planner import plan_session
    from poison.personas.storage import data_dir

    if browser not in ("chrome", "msedge", "chromium"):
        console.print("--browser must be chrome, msedge, or chromium")
        raise typer.Exit(2)
    persona = _require_household().find(name)
    if persona is None:
        console.print(f"No persona matching {name!r}.")
        raise typer.Exit(1)
    plan = plan_session(persona, date.today(), index=index, max_pages=pages)
    label = LABELS.get(plan.topic, plan.topic)
    console.print(
        f"{persona.display_name} is in the mood for [bold]{label}[/bold]: "
        f"{plan.pages} pages, ~{plan.planned_seconds / 60:.1f} min, starting at {plan.start_url}"
    )
    if dry_run:
        console.print_json(plan.model_dump_json())
        return

    from poison.browser.driver import DriverOptions, profile_dir_for, run_session

    opts = DriverOptions(browser=browser, headless=headless, time_scale=0.1 if fast else 1.0)
    result = run_session(
        plan, persona, profile_dir_for(data_dir(), persona), opts, log=logbook.append
    )
    for url in result.visited:
        console.print(f"  visited {url}")
    if result.aborted:
        console.print(
            f"[yellow]Stopped early: {result.aborted}. Backing off is deliberate.[/yellow]"
        )
    console.print(f"Log: {logbook.log_path()}")


@app.command()
def where() -> None:
    """Show where Poison stores its data."""
    console.print(str(household_path()))

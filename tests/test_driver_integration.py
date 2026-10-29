"""Drive a real (bundled, headless) Chromium against a local site."""

import functools
import http.server
import threading
from datetime import date

import pytest

from poison.behavior.planner import SessionPlan
from poison.browser.driver import DriverOptions, profile_dir_for, run_session
from poison.config import Limits, Settings
from poison.personas.generator import RuleBasedGenerator
from poison.safety import killswitch
from poison.safety.guard import Guard
from poison.store import Store


def _have_chromium():
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            pw.chromium.launch(headless=True).close()
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _have_chromium(), reason="playwright chromium not installed")

PAGES = {
    "robots.txt": "User-agent: *\nDisallow: /private/\n",
    "index.html": """<html><head><title>Garden Weekly</title></head><body>
        <a href="/garden-tips.html">Ten easy garden tips for beginners</a>
        <a href="/login">Sign in</a>
        <a href="/private/secret-garden.html">The secret garden plot guide</a>
        </body></html>""",
    "garden-tips.html": """<html><head><title>Garden tips</title></head><body>
        <p>Grow tomatoes.</p><a href="/grow-herbs.html">How to grow herbs on a windowsill</a>
        </body></html>""",
    "grow-herbs.html": "<html><head><title>Herbs</title></head><body><p>Basil.</p></body></html>",
    "challenge.html": "<html><head><title>Just a moment...</title></head><body>x</body></html>",
}


@pytest.fixture
def site(tmp_path):
    root = tmp_path / "site"
    (root / "private").mkdir(parents=True)
    for name, body in PAGES.items():
        (root / name).write_text(body)
    (root / "private" / "secret-garden.html").write_text("<title>secret</title>")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def _plan(persona, start, pages=4):
    return SessionPlan(
        persona_id=persona.id,
        persona_name=persona.display_name,
        day=date(2026, 11, 2),
        index=0,
        seed=7,
        topic="gardening",
        keywords=("garden", "grow"),
        start_url=start,
        dwell_seconds=(0.3,) * pages,
    )


def _persona():
    return RuleBasedGenerator().household(size=1, seed=4, timezone="America/New_York").personas[0]


@pytest.fixture
def guard():
    """A real Guard over a real store: the driver's only source of permission."""
    settings = Settings(
        quiet_start_hour=0,
        quiet_end_hour=0,
        limits=Limits(min_session_gap_minutes=0, challenge_cooldown_hours=0),
    )
    with Store.open() as store:
        yield Guard(store=store, settings=settings, persona_id="p1", session="test#0")


def test_session_follows_topic_links_and_respects_robots(site, tmp_path, guard):
    persona = _persona()
    result = run_session(
        _plan(persona, f"{site}/index.html"),
        persona,
        profile_dir_for(tmp_path, persona),
        guard,
        DriverOptions(browser="chromium", headless=True),
    )
    events = list(guard.store.all_events())
    assert result.aborted is None and result.started
    assert result.visited[0].endswith("/index.html")
    assert all("/private/" not in u and "login" not in u for u in result.visited)
    assert any(u.endswith("/grow-herbs.html") for u in result.visited)
    kinds = [e["event"] for e in events]
    assert kinds[0] == "session_start" and kinds[-1] == "session_end"
    assert (tmp_path / "profiles" / str(persona.id)).exists()


def test_session_backs_off_on_challenge(site, tmp_path, guard):
    persona = _persona()
    result = run_session(
        _plan(persona, f"{site}/challenge.html"),
        persona,
        profile_dir_for(tmp_path, persona),
        guard,
        DriverOptions(browser="chromium", headless=True),
    )
    assert result.aborted == "challenge"
    assert result.visited == []
    assert guard.store.count_today("challenge") == 1


def test_guard_refusal_opens_no_browser(site, tmp_path, guard):
    """A blocked session must not launch Chromium at all."""
    killswitch.pause("testing")
    try:
        result = run_session(
            _plan(persona := _persona(), f"{site}/index.html"),
            persona,
            profile_dir_for(tmp_path, persona),
            guard,
            DriverOptions(browser="chromium", headless=True),
        )
    finally:
        killswitch.resume()
    assert not result.started and result.aborted == "paused"
    assert [e["event"] for e in guard.store.all_events()] == ["session_blocked"]


def test_scheduler_drives_real_browser_and_deduplicates(site, tmp_path, monkeypatch):
    from test_scheduler import DAY, household, settings

    from poison.behavior.catalog import TOPIC_SITES
    from poison.personas.schema import Dist
    from poison.scheduler.plan import day_plan
    from poison.scheduler.runner import run_once

    home = household()
    people = [
        p.model_copy(
            update={
                "habits": p.habits.model_copy(
                    update={
                        "dwell_seconds": Dist(mean=0.1, sd=0, low=0.1, high=0.1),
                        "pages_per_session": Dist(mean=4, sd=0, low=4, high=4),
                    }
                )
            }
        )
        for p in home.personas
    ]
    home = home.model_copy(update={"personas": people})
    for topic in TOPIC_SITES:
        monkeypatch.setitem(TOPIC_SITES, topic, (f"{site}/index.html",))
    config = settings(pages_per_day=3)
    due = day_plan(home, config, DAY)[0]
    db = tmp_path / "scheduler.db"
    with Store.open(db) as store:
        outcome = run_once(
            home,
            config,
            store,
            clock=lambda: due.start_at,
            opts=DriverOptions(browser="chromium", headless=True, time_scale=0.1),
            profiles_base=tmp_path,
        )
        assert outcome.ran and outcome.result.aborted is None
        assert len(outcome.result.visited) == 3
        assert store.count_today("visit", day=str(DAY)) == 3
        assert store.sessions_today(day=str(DAY)) == 1
    with Store.open(db) as store:
        replay = run_once(home, config, store, clock=lambda: due.start_at)
        assert replay.reason == "nothing_due"
        assert store.sessions_today(day=str(DAY)) == 1

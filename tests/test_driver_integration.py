"""Drive a real (bundled, headless) Chromium against a local site."""

import functools
import http.server
import threading
from datetime import date
from pathlib import Path

import pytest

from poison.behavior.planner import SessionPlan
from poison.browser.driver import DriverOptions, profile_dir_for, run_session
from poison.personas.generator import RuleBasedGenerator


def _have_chromium():
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            return Path(pw.chromium.executable_path).exists()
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


def test_session_follows_topic_links_and_respects_robots(site, tmp_path):
    persona = _persona()
    events = []
    result = run_session(
        _plan(persona, f"{site}/index.html"),
        persona,
        profile_dir_for(tmp_path, persona),
        DriverOptions(browser="chromium", headless=True),
        log=events.append,
    )
    assert result.aborted is None
    assert result.visited[0].endswith("/index.html")
    assert all("/private/" not in u and "login" not in u for u in result.visited)
    assert any(u.endswith("/grow-herbs.html") for u in result.visited)
    kinds = [e["event"] for e in events]
    assert kinds[0] == "session_start" and kinds[-1] == "session_end"
    assert (tmp_path / "profiles" / str(persona.id)).exists()


def test_session_backs_off_on_challenge(site, tmp_path):
    persona = _persona()
    events = []
    result = run_session(
        _plan(persona, f"{site}/challenge.html"),
        persona,
        profile_dir_for(tmp_path, persona),
        DriverOptions(browser="chromium", headless=True),
        log=events.append,
    )
    assert result.aborted == "challenge"
    assert result.visited == []
    assert any(e["event"] == "challenge" for e in events)

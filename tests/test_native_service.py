from datetime import UTC, datetime

import pytest

from poison import __version__
from poison.config import Settings, save_settings
from poison.native.service import Bridge
from poison.personas.generator import RuleBasedGenerator
from poison.personas.storage import data_dir, save_household
from poison.safety import killswitch
from poison.store import Store

NOW = datetime(2026, 11, 2, 17, tzinfo=UTC)


def request(op="hello", **fields):
    return {"v": 1, "id": "request-1", "op": op, **fields}


def test_hello_reports_read_only_capabilities_without_creating_state(tmp_path, monkeypatch):
    home = tmp_path / "missing"
    monkeypatch.setenv("POISON_HOME", str(home))
    reply = Bridge().handle(request())
    assert reply == {
        "v": 1,
        "id": "request-1",
        "ok": True,
        "result": {
            "engine_version": __version__,
            "protocol_version": 1,
            "operations": ["hello", "status", "next"],
            "execution_enabled": False,
        },
    }
    assert not home.exists()


@pytest.mark.parametrize(
    "changes, code",
    [
        ({"op": "open"}, "invalid_request"),
        ({"op": "pause"}, "invalid_request"),
        ({"v": 2}, "unsupported_version"),
        ({"v": True}, "invalid_request"),
        ({"v": "1"}, "invalid_request"),
        ({"id": ""}, "invalid_request"),
        ({"id": "x" * 65}, "invalid_request"),
        ({"id": "bad\nidentifier"}, "invalid_request"),
        ({"url": "https://example.com"}, "invalid_request"),
        ({"op": "hello", "password": "do-not-echo-this"}, "invalid_request"),
    ],
)
def test_strict_envelope_rejects_mutations_unknown_fields_and_versions(changes, code):
    message = request(**changes)
    reply = Bridge().handle(message)
    assert reply["ok"] is False and reply["error"] == {"code": code}
    assert "do-not-echo-this" not in str(reply)
    if "id" in changes:
        assert reply["id"] is None


def test_missing_required_fields_are_a_safe_error():
    reply = Bridge().handle({})
    assert reply == {"v": 1, "id": None, "ok": False, "error": {"code": "invalid_request"}}


def test_status_without_household_does_not_initialize_state(tmp_path, monkeypatch):
    home = tmp_path / "missing"
    monkeypatch.setenv("POISON_HOME", str(home))
    reply = Bridge().handle(request("status"))
    assert reply["ok"] is True
    assert reply["result"]["initialized"] is False
    assert reply["result"]["execution_enabled"] is False
    assert not home.exists()


def initialize():
    home = RuleBasedGenerator().household(seed=42, today=NOW.date(), timezone="America/New_York")
    save_household(home)
    save_settings(Settings())
    return home


def test_status_reads_guard_counts_and_never_appends_events():
    initialize()
    with Store.open() as store:
        for _ in range(3):
            store.record({"event": "visit", "day": "2026-11-02"}, now=NOW)
        store.record({"event": "session_start", "day": "2026-11-02"}, now=NOW)
    reply = Bridge(clock=lambda: NOW).handle(request("status"))
    assert reply["ok"] is True
    result = reply["result"]
    assert result["timezone"] == "America/New_York" and result["day"] == "2026-11-02"
    assert result["pages_today"] == 3 and result["pages_remaining"] == 15
    assert result["sessions_today"] == 1
    assert result["eligible"] == {"allowed": False, "reason": "session_gap"}
    with Store.open() as store:
        assert len(list(store.all_events())) == 4


def test_status_reloads_pause_and_config_between_messages():
    initialize()
    bridge = Bridge(clock=lambda: NOW)
    assert bridge.handle(request("status"))["result"]["eligible"]["allowed"]
    killswitch.pause("do not expose this private reason")
    save_settings(Settings(activity="medium"))
    reply = bridge.handle(request("status"))
    assert reply["result"]["activity"] == "medium"
    assert reply["result"]["eligible"] == {"allowed": False, "reason": "paused"}
    assert "do not expose this private reason" not in str(reply)


def test_next_uses_same_scheduler_and_history_without_consuming_a_slot():
    from poison.scheduler.plan import day_plan

    home = initialize()
    planned = day_plan(home, Settings(), NOW.date())
    assert planned
    due = planned[0]
    with Store.open() as store:
        store.record(
            {
                "event": "session_start",
                "persona": due.persona_id,
                "session": due.label,
                "day": str(NOW.date()),
            },
            now=NOW,
        )
    reply = Bridge(clock=lambda: NOW).handle(request("next"))
    assert reply["ok"]
    result = reply["result"]
    assert result["authorization"] is False
    assert len(result["proposals"]) == len(planned)
    target = next(
        p
        for p in result["proposals"]
        if p["persona_id"] == due.persona_id and p["index"] == due.index
    )
    assert target["state"] == "ran" and target["start_at"] == due.start_at.isoformat()
    assert "start_url" not in str(reply)
    with Store.open() as store:
        assert len(list(store.all_events())) == 1


def test_bad_config_has_safe_error_and_does_not_break_hello():
    initialize()
    (data_dir() / "config.json").write_text('{"secret-path": "/Users/private/password"}')
    bridge = Bridge()
    reply = bridge.handle(request("status"))
    assert reply == {"v": 1, "id": "request-1", "ok": False, "error": {"code": "state_unavailable"}}
    assert bridge.handle(request())["ok"] is True


def test_first_preview_with_household_does_not_create_database():
    initialize()
    reply = Bridge(clock=lambda: NOW).handle(request("next"))
    assert reply["ok"] and "proposals" in reply["result"]
    assert not (data_dir() / "poison.db").exists()


def test_status_tracks_real_kernel_lock_without_creating_an_absent_guard():
    import os
    import subprocess
    import sys

    from poison.runlock import LOCK_FILE

    initialize()
    bridge = Bridge(clock=lambda: NOW)
    guard_path = data_dir() / (LOCK_FILE + ".guard")
    assert not bridge.handle(request("status"))["result"]["running"]
    assert not guard_path.exists()
    source = (
        "import sys\n"
        "from poison.runlock import session_lock\n"
        "with session_lock('native-status-test'):\n"
        " print('held', flush=True)\n"
        " sys.stdin.readline()\n"
    )
    child = subprocess.Popen(
        [sys.executable, "-u", "-c", source],
        env=os.environ.copy(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout is not None and child.stdin is not None
        assert child.stdout.readline().strip() == "held"
        assert bridge.handle(request("status"))["result"]["running"]
        child.communicate("exit\n", timeout=10)
        assert child.returncode == 0
        assert not bridge.handle(request("status"))["result"]["running"]
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=10)
    assert not (data_dir() / "poison.db").exists()

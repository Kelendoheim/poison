"""Pause / stop switch (ADR-005).

A file, not a database row or a signal: the user can stop Poison with `touch`,
see why it stopped with `cat`, and it still works when the CLI, the daemon, or
the database does not. The Guard re-reads it before every navigation, so a pause
takes effect within one page rather than at the end of a session.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from poison.personas.storage import data_dir

PAUSE_FILE = "PAUSED"


@dataclass(frozen=True)
class PauseState:
    reason: str
    since: str


def pause_path() -> Path:
    return data_dir() / PAUSE_FILE


def pause(reason: str = "paused by the user", path: Path | None = None) -> PauseState:
    path = path or pause_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    state = PauseState(reason=reason, since=datetime.now(UTC).isoformat(timespec="seconds"))
    path.write_text(json.dumps({"reason": state.reason, "since": state.since}), encoding="utf-8")
    return state


def resume(path: Path | None = None) -> bool:
    """Clear the pause. True if Poison was paused."""
    path = path or pause_path()
    existed = path.exists()
    path.unlink(missing_ok=True)
    return existed


def pause_state(path: Path | None = None) -> PauseState | None:
    """The current pause, if any. An empty or hand-made file still counts."""
    path = path or pause_path()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return PauseState(reason=str(data["reason"]), since=str(data["since"]))
    except (OSError, ValueError, KeyError, TypeError):
        return PauseState(reason="paused (sentinel file present)", since="unknown")


def is_paused(path: Path | None = None) -> bool:
    return pause_state(path) is not None

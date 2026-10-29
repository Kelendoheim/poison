"""One browsing session at a time per install (ADR-002).

Budget checks read then write, so two concurrent sessions could both pass. A
single lock removes that race, and taking turns is also the more plausible
household. The lock is a file so a crashed process can be diagnosed by reading
it, and stale locks are reclaimed rather than requiring a manual unlock.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from poison.personas.storage import data_dir

LOCK_FILE = "session.lock"
STALE_AFTER_SECONDS = 6 * 3600


class SessionBusy(RuntimeError):
    """Another Poison session holds the lock."""


@dataclass(frozen=True)
class LockInfo:
    pid: int
    started_at: str
    label: str

    @property
    def age_seconds(self) -> float:
        started = datetime.fromisoformat(self.started_at)
        return (datetime.now(UTC) - started).total_seconds()


def lock_path() -> Path:
    return data_dir() / LOCK_FILE


def read_lock(path: Path | None = None) -> LockInfo | None:
    path = path or lock_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return LockInfo(pid=int(data["pid"]), started_at=data["started_at"], label=data["label"])
    except (OSError, ValueError, KeyError):
        return None


def _process_alive(pid: int) -> bool:
    if pid == os.getpid():
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:  # exists, owned by someone else
        return True
    except (OSError, AttributeError):  # no signals (Windows): fall back to age
        return True
    return True


def is_stale(info: LockInfo) -> bool:
    return info.age_seconds > STALE_AFTER_SECONDS or not _process_alive(info.pid)


@contextmanager
def session_lock(label: str = "session", path: Path | None = None) -> Iterator[Path]:
    """Hold the install-wide session lock, or raise SessionBusy."""
    path = path or lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = read_lock(path)
    if existing is not None:
        if not is_stale(existing):
            raise SessionBusy(
                f"another session is running (pid {existing.pid}, started {existing.started_at})"
            )
        path.unlink(missing_ok=True)
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:  # lost a race with another process
        raise SessionBusy("another session is starting") from exc
    payload = {
        "pid": os.getpid(),
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "label": label,
    }
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(payload))
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)

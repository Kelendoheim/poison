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


def session_active(path: Path | None = None) -> bool:
    """Probe kernel ownership without removing the guard or diagnostic metadata."""
    from filelock import FileLock, Timeout

    path = path or lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    gate = FileLock(str(path) + ".guard", timeout=0)
    try:
        gate.acquire()
    except Timeout:
        return True
    else:
        gate.release()
        return False


@contextmanager
def session_lock(label: str = "session", path: Path | None = None) -> Iterator[Path]:
    """Hold a kernel-backed install-wide lock, or raise SessionBusy.

    The persistent .guard file is the lock inode; never unlink it. session.lock
    is diagnostic metadata only. A dead process releases the kernel lock even
    if its metadata remains. A live process's lock never expires by age.
    """
    from filelock import FileLock, Timeout

    path = path or lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    gate = FileLock(str(path) + ".guard", timeout=0)
    try:
        gate.acquire()
    except Timeout as exc:
        raise SessionBusy("another session is running or starting") from exc
    try:
        payload = {
            "pid": os.getpid(),
            "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "label": label,
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        try:
            yield path
        finally:
            path.unlink(missing_ok=True)
    finally:
        gate.release()

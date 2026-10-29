"""Read-only protocol operations. No browser, network or mutation dispatch."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from poison import __version__
from poison.config import CONFIG_FILE, load_settings
from poison.personas.storage import HOUSEHOLD_FILE, data_dir, load_household
from poison.runlock import LOCK_FILE, session_active
from poison.safety.guard import guard_for
from poison.scheduler.history import load_history
from poison.scheduler.plan import day_plan, describe
from poison.store import DB_FILE, Store

PROTOCOL_VERSION = 1
OPERATIONS = ("hello", "status", "next")


def error(request_id: str | None, code: str) -> dict[str, Any]:
    return {"v": PROTOCOL_VERSION, "id": request_id, "ok": False, "error": {"code": code}}


class Bridge:
    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self.clock = clock or (lambda: datetime.now(UTC))

    def handle(self, message: dict[str, Any]) -> dict[str, Any]:
        raw_id = message.get("id")
        safe_id = (
            raw_id
            if isinstance(raw_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", raw_id)
            else None
        )
        if type(message.get("v")) is not int:
            return error(safe_id, "invalid_request")
        if message["v"] != PROTOCOL_VERSION:
            return error(safe_id, "unsupported_version")
        if set(message) != {"v", "id", "op"} or safe_id is None or message["op"] not in OPERATIONS:
            return error(safe_id, "invalid_request")
        if message["op"] == "hello":
            result = {
                "engine_version": __version__,
                "protocol_version": PROTOCOL_VERSION,
                "operations": list(OPERATIONS),
                "execution_enabled": False,
            }
        else:
            try:
                result = self._inspect(message["op"])
            except (OSError, sqlite3.Error, ValueError, RuntimeError, ZoneInfoNotFoundError):
                return error(safe_id, "state_unavailable")
        return {"v": PROTOCOL_VERSION, "id": safe_id, "ok": True, "result": result}

    def _inspect(self, operation: str) -> dict[str, Any]:
        base = data_dir(create=False)
        home = load_household(base / HOUSEHOLD_FILE)
        settings = load_settings(base / CONFIG_FILE)
        if home is None:
            return {"initialized": False, "execution_enabled": False}
        moment = self.clock()
        if moment.tzinfo is None or moment.utcoffset() is None:
            raise ValueError("an aware clock is required")
        local = moment.astimezone(ZoneInfo(home.timezone))
        with Store.open_readonly(base / DB_FILE) as store:
            guard = guard_for(store, settings, timezone=home.timezone)
            guard.now = lambda: moment
            verdict = guard.session_allowed()
            result = {
                "initialized": True,
                "execution_enabled": False,
                "timezone": home.timezone,
                "day": local.date().isoformat(),
                "mode": settings.mode,
                "activity": settings.activity,
                "budget": settings.budget.model_dump(),
                "pages_today": guard.pages_today(),
                "pages_remaining": guard.pages_remaining_today(),
                "sessions_today": guard.sessions_today(),
                "paused": verdict.reason == "paused",
                "running": (base / (LOCK_FILE + ".guard")).exists()
                and session_active(base / LOCK_FILE),
                "eligible": {"allowed": verdict.allowed, "reason": verdict.reason},
            }
            if operation == "next":
                proposals = day_plan(home, settings, local.date())
                history = load_history(store, local.date().isoformat())
                result["authorization"] = False
                result["proposals"] = [
                    {
                        "persona_id": p.persona_id,
                        "persona_name": p.persona_name,
                        "day": p.day.isoformat(),
                        "index": p.index,
                        "start_at": p.start_at.isoformat(),
                        "expires_at": p.expires_at.isoformat(),
                        "state": state,
                    }
                    for p, state in describe(proposals, local, history)
                ]
            return result

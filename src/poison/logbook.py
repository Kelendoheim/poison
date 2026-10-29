"""Local session log (JSON Lines). Feeds the eval harness later; never leaves the machine."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from poison.personas.storage import data_dir


def log_path() -> Path:
    path = data_dir() / "logs" / "sessions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def append(event: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    record = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), **event}
    with (path or log_path()).open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=str) + "\n")
    return record

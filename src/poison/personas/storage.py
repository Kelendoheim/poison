"""Local storage. Everything stays on the user's machine."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from platformdirs import user_data_dir

from poison.personas.schema import Household

HOUSEHOLD_FILE = "household.json"


def data_dir(*, create: bool = True) -> Path:
    override = os.environ.get("POISON_HOME")
    path = Path(override) if override else Path(user_data_dir("poison", appauthor=False))
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def household_path() -> Path:
    return data_dir() / HOUSEHOLD_FILE


def save_household(household: Household, path: Path | None = None) -> Path:
    path = path or household_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".household-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(household.model_dump_json(indent=2))
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def load_household(path: Path | None = None) -> Household | None:
    path = path or household_path()
    if not path.exists():
        return None
    return Household.model_validate_json(path.read_text(encoding="utf-8"))

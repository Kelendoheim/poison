"""User settings: how much noise, when, and how gently.

Defaults are deliberately timid. The activity level is the one dial a person
should have to think about; everything else has a sane value and an escape
hatch. The Milestone 7 wizard writes this same model, so there is one definition
of "what the user asked for" across CLI, daemon, and app.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from poison.personas.storage import data_dir

CONFIG_FILE = "config.json"
Activity = Literal["low", "medium", "high"]
Mode = Literal["household", "blend"]


class Budget(BaseModel):
    """Household-wide ceilings for one day."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pages_per_day: int = Field(ge=1, le=400)
    sessions_per_day: int = Field(ge=1, le=40)
    max_pages_per_session: int = Field(ge=1, le=15)


# A believable housemate beats a hyperactive one; "high" is still gentle.
ACTIVITY_BUDGETS: dict[Activity, Budget] = {
    "low": Budget(pages_per_day=18, sessions_per_day=3, max_pages_per_session=6),
    "medium": Budget(pages_per_day=40, sessions_per_day=6, max_pages_per_session=8),
    "high": Budget(pages_per_day=80, sessions_per_day=10, max_pages_per_session=10),
}


class Limits(BaseModel):
    """Politeness and IP-reputation guards, applied per domain and household-wide."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    domain_cooldown_minutes: int = Field(default=20, ge=0, le=1440)
    domain_pages_per_day: int = Field(default=8, ge=1, le=100)
    min_session_gap_minutes: int = Field(default=45, ge=0, le=1440)
    challenge_cooldown_hours: int = Field(default=12, ge=0, le=168)
    # How late a missed session may still run. Past this it is dropped, never queued.
    catch_up_grace_minutes: int = Field(default=90, ge=0, le=720)
    keep_log_days: int = Field(default=120, ge=7, le=3650)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Mode = "household"
    activity: Activity = "low"
    browser: str = "chrome"
    headless: bool = False
    # Local hours [start, end); wraps past midnight. Nothing runs inside them.
    quiet_start_hour: int = Field(default=23, ge=0, le=23)
    quiet_end_hour: int = Field(default=7, ge=0, le=23)
    limits: Limits = Limits()
    # Set only to override the activity preset.
    pages_per_day: int | None = Field(default=None, ge=1, le=400)
    sessions_per_day: int | None = Field(default=None, ge=1, le=40)
    max_pages_per_session: int | None = Field(default=None, ge=1, le=15)

    @model_validator(mode="after")
    def _check_browser(self) -> Settings:
        if self.browser not in ("chrome", "msedge", "chromium"):
            raise ValueError("browser must be chrome, msedge, or chromium")
        return self

    @property
    def budget(self) -> Budget:
        preset = ACTIVITY_BUDGETS[self.activity]
        return Budget(
            pages_per_day=self.pages_per_day or preset.pages_per_day,
            sessions_per_day=self.sessions_per_day or preset.sessions_per_day,
            max_pages_per_session=self.max_pages_per_session or preset.max_pages_per_session,
        )

    def in_quiet_hours(self, when: datetime) -> bool:
        start, end, hour = self.quiet_start_hour, self.quiet_end_hour, when.hour
        if start == end:
            return False
        if start < end:
            return start <= hour < end
        return hour >= start or hour < end  # wraps midnight


def config_path() -> Path:
    return data_dir() / CONFIG_FILE


def load_settings(path: Path | None = None) -> Settings:
    """Load settings, falling back to defaults when there is no config yet."""
    path = path or config_path()
    if not path.exists():
        return Settings()
    return Settings.model_validate_json(path.read_text(encoding="utf-8"))


def save_settings(settings: Settings, path: Path | None = None) -> Path:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".config-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(settings.model_dump_json(indent=2))
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def update_settings(path: Path | None = None, **changes: object) -> Settings:
    """Apply a partial change on disk; unknown keys raise."""
    current = load_settings(path).model_dump()
    nested = {k: v for k, v in changes.items() if v is not None and k in Limits.model_fields}
    flat = {k: v for k, v in changes.items() if v is not None and k not in Limits.model_fields}
    if nested:
        current["limits"] = {**current.get("limits", {}), **nested}
    updated = Settings.model_validate({**current, **flat})
    save_settings(updated, path)
    return updated


def json_defaults() -> str:
    return json.dumps(Settings().model_dump(), indent=2, default=str)

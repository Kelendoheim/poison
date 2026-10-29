"""Firefox manifest description; generation never registers or installs it."""

import os
from pathlib import Path

APPLICATION_NAME = "org.poison.bridge"
EXTENSION_ID = "poison@helpful-hal.local"


def make_manifest(executable: Path, *, platform: str) -> dict[str, object]:
    if platform not in ("darwin", "linux"):
        raise ValueError("unsupported native host platform")
    if not executable.is_absolute():
        raise ValueError("native host path must be absolute")
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError("native host path must identify an executable file")
    return {
        "name": APPLICATION_NAME,
        "description": "Poison read-only native bridge",
        "path": str(executable),
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }

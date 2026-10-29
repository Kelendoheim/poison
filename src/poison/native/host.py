"""Standalone native host: stdout is reserved for Firefox frames, never CLI UI."""

from __future__ import annotations

import sys
from pathlib import Path

from poison.native.manifest import APPLICATION_NAME, EXTENSION_ID


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if (
        sys.platform not in ("linux", "darwin")
        or len(args) != 2
        or args[1] != EXTENSION_ID
        or not Path(args[0]).is_absolute()
        or Path(args[0]).name != APPLICATION_NAME + ".json"
    ):
        sys.stderr.write("Native bridge caller refused.\n")
        return 2
    from poison.native.framing import FrameError, read_message, write_message
    from poison.native.service import Bridge

    bridge = Bridge()
    try:
        while True:
            message = read_message(sys.stdin.buffer)
            if message is None:
                return 0
            write_message(sys.stdout.buffer, bridge.handle(message))
    except FrameError:
        sys.stderr.write("Invalid native message.\n")
        return 1
    except Exception:
        # This process boundary must fail closed without leaking local state
        # through an unexpected exception's message or Python traceback.
        sys.stderr.write("Native bridge unavailable.\n")
        return 1

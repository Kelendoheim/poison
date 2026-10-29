"""Bounded Firefox native-messaging frames over binary streams."""

import json
import math
import struct
from typing import BinaryIO

MAX_MESSAGE_BYTES = 65536


class FrameError(ValueError):
    """The stream contains an invalid native-messaging frame."""


def _read_exact(stream: BinaryIO, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise FrameError("duplicate JSON key")
        result[key] = value
    return result


def _finite_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise FrameError("non-finite JSON number")
    return value


def read_message(stream: BinaryIO) -> dict | None:
    """Read one native message, or return None at an inter-frame EOF."""
    header = _read_exact(stream, 4)
    if not header:
        return None
    if len(header) != 4:
        raise FrameError("truncated header")
    size = struct.unpack("=I", header)[0]
    if not 0 < size <= MAX_MESSAGE_BYTES:
        raise FrameError("invalid message size")
    payload = _read_exact(stream, size)
    if len(payload) != size:
        raise FrameError("truncated payload")
    try:
        message = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_float=_finite_float,
            parse_constant=_finite_float,
        )
    except (ValueError, RecursionError):
        raise FrameError("invalid JSON payload") from None
    if not isinstance(message, dict):
        raise FrameError("message must be a JSON object")
    return message


def write_message(stream: BinaryIO, message: dict) -> None:
    """Write and flush one native message."""
    if not isinstance(message, dict):
        raise FrameError("message must be a JSON object")
    try:
        payload = json.dumps(message, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        raise FrameError("invalid outgoing JSON payload") from None
    if len(payload) > MAX_MESSAGE_BYTES:
        raise FrameError("message exceeds size limit")
    data = memoryview(struct.pack("=I", len(payload)) + payload)
    while data:
        written = stream.write(data)
        if written is None or not 0 < written <= len(data):
            raise OSError("native message write made no valid progress")
        data = data[written:]
    stream.flush()

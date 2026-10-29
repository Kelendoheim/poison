import json
import os
import struct
import subprocess
import sys

import pytest

from poison.native.host import main
from poison.native.manifest import APPLICATION_NAME, EXTENSION_ID


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["one"],
        ["/host.json", "foreign@example.org"],
        ["relative.json", EXTENSION_ID],
        [f"/{APPLICATION_NAME}.json", EXTENSION_ID, "extra"],
    ],
)
def test_native_entry_refuses_unexpected_caller_without_stdout_or_state(
    args, capsys, tmp_path, monkeypatch
):
    home = tmp_path / "untouched"
    monkeypatch.setenv("POISON_HOME", str(home))
    assert main(args) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err
    assert not home.exists()


def frame(value):
    body = json.dumps(value, ensure_ascii=False).encode("utf-8")
    return struct.pack("=I", len(body)) + body


def decode_frames(data):
    values = []
    while data:
        size = struct.unpack("=I", data[:4])[0]
        assert len(data[4 : 4 + size]) == size
        values.append(json.loads(data[4 : 4 + size]))
        data = data[4 + size :]
    return values


def invoke_host(payload, tmp_path):
    executable = str(__import__("pathlib").Path(sys.executable).parent / "poison-native")
    env = {**os.environ, "POISON_HOME": str(tmp_path / "native-data")}
    return subprocess.run(
        [executable, str(tmp_path / (APPLICATION_NAME + ".json")), EXTENSION_ID],
        input=payload,
        capture_output=True,
        timeout=10,
        env=env,
    )


def test_real_native_process_round_trips_multiple_messages_and_stays_read_only(tmp_path):
    requests = [
        {"v": 1, "id": str(i), "op": op}
        for i, op in enumerate(["hello", "status", "next", "hello"])
    ]
    result = invoke_host(b"".join(frame(r) for r in requests), tmp_path)
    assert result.returncode == 0 and result.stderr == b""
    replies = decode_frames(result.stdout)
    assert len(replies) == 4
    assert [r["id"] for r in replies] == ["0", "1", "2", "3"]
    assert all(r["ok"] for r in replies)
    assert replies[0]["result"]["execution_enabled"] is False
    assert not (tmp_path / "native-data").exists()


@pytest.mark.parametrize(
    "payload",
    [
        b"\x01",
        struct.pack("=I", 100) + b"{}",
        struct.pack("=I", 65537),
        struct.pack("=I", 1) + b"\xff",
    ],
)
def test_bad_framing_closes_process_without_protocol_or_secret_leaks(tmp_path, payload):
    result = invoke_host(payload, tmp_path)
    assert result.returncode == 1
    assert result.stdout == b""
    assert result.stderr == b"Invalid native message.\n"
    assert not (tmp_path / "native-data").exists()


def test_valid_frame_bad_request_is_recoverable_without_echoing_contents(tmp_path):
    bad = {"v": 1, "id": "bad", "op": "execute", "secret": "never echo this"}
    hello = {"v": 1, "id": "good", "op": "hello"}
    result = invoke_host(frame(bad) + frame(hello), tmp_path)
    replies = decode_frames(result.stdout)
    assert result.returncode == 0 and result.stderr == b""
    assert replies[0]["error"]["code"] == "invalid_request" and replies[1]["ok"]
    assert b"never echo this" not in result.stdout


def test_unexpected_internal_failure_never_leaks_traceback_or_paths(monkeypatch, capsys):
    from io import BytesIO
    from types import SimpleNamespace

    from poison.native.service import Bridge

    output = BytesIO()

    def broken(self, message):
        raise KeyError("private /Users/local/config-secret")

    monkeypatch.setattr(Bridge, "handle", broken)
    monkeypatch.setattr(
        sys, "stdin", SimpleNamespace(buffer=BytesIO(frame({"v": 1, "id": "x", "op": "hello"})))
    )
    monkeypatch.setattr(sys, "stdout", SimpleNamespace(buffer=output))
    assert main([f"/{APPLICATION_NAME}.json", EXTENSION_ID]) == 1
    assert output.getvalue() == b""
    assert capsys.readouterr().err == "Native bridge unavailable.\n"

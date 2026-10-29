"""Exercise the session lock with a real second process and abrupt process exit."""

import os
import subprocess
import sys

import pytest

from poison.runlock import SessionBusy, read_lock, session_lock


def test_other_process_excludes_parent_and_crash_releases_kernel_lock():
    source = (
        "import os,sys\n"
        "from poison.runlock import session_lock\n"
        "with session_lock('child'):\n"
        " print('held', flush=True)\n"
        " sys.stdin.readline()\n"
        " os._exit(0)\n"  # deliberately skip all Python cleanup
    )
    child = subprocess.Popen(
        [sys.executable, "-u", "-c", source],
        env=os.environ.copy(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    from typer.testing import CliRunner

    from poison.cli import app

    try:
        assert child.stdout is not None and child.stdin is not None
        assert child.stdout.readline().strip() == "held"
        live = CliRunner().invoke(app, ["status"])
        assert live.exit_code == 0 and "browsing" in live.output
        with pytest.raises(SessionBusy), session_lock("parent"):
            pytest.fail("parent acquired a session owned by the child")
        child.stdin.write("exit\n")
        child.stdin.flush()
        assert child.wait(timeout=10) == 0
        metadata = read_lock()
        assert metadata is not None and metadata.label == "child"
        status = CliRunner().invoke(app, ["status"])
        assert status.exit_code == 0 and "idle" in status.output
        assert "Session in flight" not in status.output
        with session_lock("recovered"):
            recovered = read_lock()
            assert recovered is not None and recovered.label == "recovered"
        assert read_lock() is None
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=10)

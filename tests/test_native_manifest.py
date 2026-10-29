from pathlib import Path

import pytest

from poison.native.manifest import APPLICATION_NAME, EXTENSION_ID, make_manifest


@pytest.mark.parametrize("platform", ["darwin", "linux"])
def test_manifest_uses_exact_addon_and_an_absolute_executable(tmp_path, platform):
    executable = tmp_path / "Application Support" / "poison-native"
    executable.parent.mkdir()
    executable.write_text("#!/bin/sh\nexit 0\n")
    executable.chmod(0o700)
    assert make_manifest(executable, platform=platform) == {
        "name": APPLICATION_NAME,
        "description": "Poison read-only native bridge",
        "path": str(executable),
        "type": "stdio",
        "allowed_extensions": [EXTENSION_ID],
    }
    assert sorted(p.name for p in executable.parent.iterdir()) == ["poison-native"]


@pytest.mark.parametrize("platform", ["win32", "unsupported"])
def test_manifest_rejects_unsupported_launch_platform(tmp_path, platform):
    with pytest.raises(ValueError, match="platform"):
        make_manifest(tmp_path / "poison-native", platform=platform)


def test_manifest_rejects_relative_missing_and_nonexecutable_paths(tmp_path):
    with pytest.raises(ValueError, match="absolute"):
        make_manifest(Path("relative"), platform="darwin")
    with pytest.raises(ValueError, match="executable"):
        make_manifest(tmp_path / "missing", platform="darwin")
    path = tmp_path / "host"
    path.write_text("not executable")
    path.chmod(0o600)
    with pytest.raises(ValueError, match="executable"):
        make_manifest(path, platform="darwin")


def test_cli_manifest_prints_json_without_registration(tmp_path, monkeypatch):
    import json
    import sys

    from typer.testing import CliRunner

    from poison.cli import app

    monkeypatch.setenv("HOME", str(tmp_path))
    result = CliRunner().invoke(app, ["native-manifest"])
    assert result.exit_code == 0, result.output
    manifest = json.loads(result.output)
    assert manifest["allowed_extensions"] == [EXTENSION_ID]
    assert manifest["path"] == str(Path(sys.executable).parent / "poison-native")
    assert not (tmp_path / "Library").exists()
    assert not (tmp_path / ".mozilla").exists()

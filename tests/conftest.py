import pytest


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("POISON_HOME", str(tmp_path / "poison-home"))

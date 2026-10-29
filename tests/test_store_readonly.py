import sqlite3

import pytest

from poison.personas.storage import data_dir
from poison.store import Store


def test_read_only_store_observes_events_and_refuses_writes(tmp_path):
    path = tmp_path / "events.db"
    with Store.open(path) as store:
        store.record({"event": "visit", "day": "2026-11-01"})
    with Store.open_readonly(path) as store:
        assert store.count_today("visit", day="2026-11-01") == 1
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            store.record({"event": "visit"})
    with Store.open(path) as store:
        assert len(list(store.all_events())) == 1


def test_missing_read_only_store_is_empty_and_creates_no_files(tmp_path):
    path = tmp_path / "missing" / "events.db"
    with Store.open_readonly(path) as store:
        assert store.count_today("visit") == 0
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            store.record({"event": "visit"})
    assert not path.parent.exists()


def test_read_only_store_never_migrates_an_unknown_schema(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA user_version=0")
        conn.execute("CREATE TABLE sentinel (value TEXT)")
    with pytest.raises(RuntimeError):
        Store.open_readonly(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 0
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='events'").fetchone() is None


def test_data_directory_can_be_resolved_without_creating_it(tmp_path, monkeypatch):
    home = tmp_path / "not-created"
    monkeypatch.setenv("POISON_HOME", str(home))
    assert data_dir(create=False) == home
    assert not home.exists()


def test_read_only_snapshot_stays_consistent_across_writer_commits(tmp_path):
    path = tmp_path / "snapshot.db"
    day = "2026-11-01"
    with Store.open(path) as writer:
        writer.record({"event": "visit", "day": day})
        with Store.open_readonly(path) as snapshot:
            assert snapshot.count_today("visit", day=day) == 1
            writer.record({"event": "visit", "day": day})
            assert writer.count_today("visit", day=day) == 2
            assert snapshot.count_today("visit", day=day) == 1
        with Store.open_readonly(path) as refreshed:
            assert refreshed.count_today("visit", day=day) == 2

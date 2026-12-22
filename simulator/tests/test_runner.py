import sqlite3
from contextlib import closing
from threading import Event

import pytest

from simulator.main import CONFIG, execute
from simulator.sqlite_writer import reset


def test_progress_and_ids(tmp_path):
    path = tmp_path / "test.db"
    reports = []
    assert (
        execute(
            CONFIG,
            "normal",
            database_path=path,
            overrides={"batchSize": 3, "repeat": 2, "intervalMs": 0},
            progress=reports.append,
        )
        == 8
    )
    assert [p.events for p in reports] == [3, 6, 8]
    assert reports[-1].orders == 4
    assert reports[-1].total == 8
    execute(CONFIG, "after-filled", database_path=path, overrides={"intervalMs": 0})
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "select distinct id_target from target_state order by id_target"
        ).fetchall() == [(i,) for i in range(1001, 1006)]
        assert db.execute(
            "select state from target_state order by seq desc limit 1"
        ).fetchone() == ("Working",)
    reset(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("select count(*) from target_state").fetchone() == (0,)


def test_stop_after_first_commit(tmp_path):
    stop = Event()
    path = tmp_path / "test.db"
    count = execute(CONFIG, database_path=path, stop=stop, progress=lambda _: stop.set())
    assert count == 1
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("select count(*) from target_state").fetchone() == (1,)


def test_reuse_ids(tmp_path):
    reports = []
    execute(
        CONFIG,
        database_path=tmp_path / "test.db",
        overrides={"generateNewIds": False, "intervalMs": 0},
        progress=reports.append,
    )
    assert (reports[-1].events, reports[-1].orders) == (40, 2)


@pytest.mark.parametrize(
    "bad",
    [
        {"repeat": 0},
        {"batchSize": 0},
        {"intervalMs": -1},
        {"generateNewIds": 1},
        {"file": "../outside.csv"},
    ],
)
def test_invalid_settings_do_not_create_database(tmp_path, bad):
    path = tmp_path / "test.db"
    with pytest.raises(ValueError):
        execute(CONFIG, database_path=path, overrides=bad)
    assert not path.exists()


def test_same_target_on_two_servers(tmp_path):
    # Replay identical target IDs on different servers
    (tmp_path / "orders").mkdir()
    (tmp_path / "orders/normal.csv").write_text(
        "date,time,id_server,id_target,state\n"
        "2026-12-16,09:30:00,1,1001,Working\n"
        "2026-12-16,09:30:00,2,1001,Filled\n"
    )
    config = tmp_path / "simulator.yaml"
    config.write_bytes(CONFIG.read_bytes())
    path = tmp_path / "test.db"
    reports = []
    execute(
        config,
        database_path=path,
        overrides={"generateNewIds": False, "repeat": 1, "intervalMs": 0},
        progress=reports.append,
    )
    assert reports[-1].orders == 2


def test_cli_load_test(tmp_path, monkeypatch, capsys):
    # Run the CLI against a disposable database
    from shutil import copytree

    from simulator import main

    directory = tmp_path / "simulator" / "scenarios"
    copytree(CONFIG.parent, directory)
    monkeypatch.setattr(main, "CONFIG", directory / CONFIG.name)
    monkeypatch.setattr("sys.argv", ["simulator", "load-test"])
    main.main()
    assert "4000 events" in capsys.readouterr().out

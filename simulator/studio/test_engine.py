import sqlite3
from threading import Event

import pytest
from engine import DEFAULT, generate, replay, run, schema


def test_schema():
    assert schema(DEFAULT)["make"] == "i"
    for bad in ["state,s\n", "extra,z\n", "bad name,i\n"]:
        with pytest.raises(ValueError):
            schema(DEFAULT + bad)


def test_generate():
    rows = list(generate(schema(DEFAULT), 12, 42, "2026-01-05"))
    assert rows == list(generate(schema(DEFAULT), 12, 42, "2026-01-05"))
    assert len(rows) == 36
    for a, b, c in zip(rows[:12], rows[12:24], rows[24:], strict=True):
        assert a["id_target"] == b["id_target"] == c["id_target"]
        assert a["leave"] == b["make"] + b["leave"] == c["make"] + c["leave"]
        assert a["time"] < b["time"] < c["time"]


def test_sqlite(tmp_path):
    db = tmp_path / "test.db"
    rows = list(generate(schema(DEFAULT), 2, 7, "2026-01-05"))
    run(db, rows, 2, 4, 0, True, Event(), lambda *_: None)
    with sqlite3.connect(db) as con:
        assert con.execute(
            "select count(*),count(distinct id_target),min(id_target),max(make) from target_state"
        ).fetchone()[:3] == (12, 4, 1001)
        assert (
            con.execute("select count(*) from target_state where leave is not null").fetchone()[0]
            == 12
        )


def test_replay():
    text = "date,time,id_server,id_target,state\n2026-01-05,09:30:00.001,1,123,\n"
    assert replay(text)[0]["time"] == 34200001
    with pytest.raises(ValueError):
        replay(text.replace(",123,", ",,"))


def test_stop_keeps_only_committed_rows(tmp_path):
    stop = Event()
    rows = list(generate(schema(DEFAULT), 3, 5, "2026-01-05"))
    path = tmp_path / "orders.db"
    run(path, rows, 1, 2, 1000, True, stop, lambda *_: stop.set())
    with sqlite3.connect(path) as db:
        assert db.execute("select count(*) from target_state").fetchone()[0] == 2


def test_replay_preserves_blank_state_and_zero_quantity(tmp_path):
    rows = replay("date,time,id_server,id_target,state,make,leave\n2026-01-05,0,2,9,,0,\n")
    path = tmp_path / "orders.db"
    run(path, rows, 2, 1, 0, False, Event(), lambda *_: None)
    with sqlite3.connect(path) as db:
        assert db.execute("select id_target,state,make,leave from target_state").fetchall() == [
            (9, "", 0, None),
            (9, "", 0, None),
        ]

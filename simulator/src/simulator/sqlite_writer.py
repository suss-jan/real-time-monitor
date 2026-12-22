import sqlite3
from contextlib import closing


def initialize_database(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS target_state(
        seq INTEGER PRIMARY KEY, date TEXT NOT NULL, time INTEGER NOT NULL,
        id_server INTEGER NOT NULL, id_target INTEGER NOT NULL, state TEXT)""")


def get_next_target_id(conn):
    return (
        max(1000, conn.execute("SELECT coalesce(max(id_target),0) FROM target_state").fetchone()[0])
        + 1
    )


def append_rows(conn, rows):
    # Commit each batch before reporting progress
    with conn:
        conn.executemany(
            "INSERT INTO target_state(date,time,id_server,id_target,state) VALUES(?,?,?,?,?)",
            ((r.date, r.time, r.id_server, r.id_target, r.state) for r in rows),
        )


def reset(path):
    # Clear only the configured simulator table
    if path.exists():
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("DELETE FROM target_state")

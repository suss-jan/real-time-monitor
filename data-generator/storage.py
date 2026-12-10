"""Disposable synthetic SQLite lifecycle. Never replace an unrecognized database."""
from contextlib import contextmanager, closing
from pathlib import Path
import os
import sqlite3

APPLICATION_ID = 0x414C474F
SCHEMA = Path(__file__).with_name("schema.sql")
TABLES = {"source_clock", "target", "expected_schedule", "work_order", "target_metadata", "market_price"}


def prepare_database(path: Path, reset: bool, session: str, now: str) -> sqlite3.Connection:
    # Never follow links, overwrite foreign files, or remove a WAL database while in use.
    if path.is_symlink() or any(Path(str(path) + s).exists() for s in ("-wal", "-shm", "-journal")):
        raise RuntimeError("Stop all database users and remove no sidecars manually; unsafe reset refused")
    if path.exists():
        if not reset:
            raise FileExistsError(path)
        if not path.is_file() or path.stat().st_nlink != 1:
            raise RuntimeError("Unsafe database path")
        # No WAL sidecars are present: inspect the closed file without creating any.
        try:
            with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)) as reader:
                app_id = reader.execute("PRAGMA application_id").fetchone()[0]
                tables = {r[0] for r in reader.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                clocks = reader.execute("SELECT session_id FROM source_clock").fetchall()
                recognized = tables == TABLES and len(clocks) == 1 and clocks[0][0].startswith("fictional-session-")
                if not recognized or app_id not in (0, APPLICATION_ID):
                    raise RuntimeError("Refusing to delete an unrecognized database")
        except sqlite3.Error as exc:
            raise RuntimeError("Refusing to delete an unrecognized database") from exc
        # The caller must stop the backend and any external SQLite readers before a reset.
        if any(Path(str(path) + s).exists() for s in ("-wal", "-shm", "-journal")):
            raise RuntimeError("Database sidecars are present; stop all database users before reset")
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb"):
        pass
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=1000")
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
        conn.execute("INSERT INTO source_clock VALUES (?, ?, 0)", (session, now))
        conn.commit()
        return conn
    except BaseException:
        conn.close()
        raise


@contextmanager
def writer_lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = Path(str(path) + ".simulator.lock")
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.write(fd, str(os.getpid()).encode())
        yield
    finally:
        os.close(fd)
        lock.unlink()

"""Synthetic SQLite writer. Candidate backends only read this database."""
from .constants import SCHEMA

# Commit all facts and the business clock together so a poll sees a consistent tick.
def write_batch(db,b):
    with db:
        for table in ("parent","schedule","child"):
            rows=b[table]
            if rows:db.executemany(f"INSERT INTO {table} VALUES ("+",".join("?" for _ in rows[0])+")",rows)
        db.execute("UPDATE clock SET tick=?",(b["tick"],))


def initialize_database(db, fixture):
    """Set WAL mode and create tables before the backend starts; seed tick zero."""
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.executescript(SCHEMA)
    write_batch(db, fixture["batches"][0])

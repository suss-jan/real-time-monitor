"""Generate or replay one intraday target_state stream."""

import csv
import io
import math
import random
import re
import sqlite3
from contextlib import closing
from datetime import date, time
from pathlib import Path

DEFAULT = Path(__file__).with_name("target_state.csv").read_text(encoding="utf-8")
CORE = {"date": "d", "time": "t", "id_server": "i", "id_target": "i", "state": "s"}
KNOWN = CORE | {"make": "i", "leave": "i"}
SQL = {
    "d": "TEXT",
    "t": "INTEGER",
    "i": "INTEGER",
    "j": "INTEGER",
    "s": "TEXT",
    "f": "REAL",
    "b": "INTEGER",
}


def check_name(name):
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", name) or name in {
        "seq",
        "rowid",
        "_rowid_",
        "oid",
    }:
        raise ValueError(f"Invalid or reserved field {name!r}")


def schema(text):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    if next(reader, []) != ["field", "type"]:
        raise ValueError("Expected field,type as the first row")
    fields = {}
    for number, row in enumerate(reader, 2):
        if not row:
            continue
        if len(row) != 2:
            raise ValueError(f"Expected two values on line {number}")
        name, code = (v.strip().lower() for v in row)
        check_name(name)
        if name in fields or code not in SQL or KNOWN.get(name, code) != code:
            raise ValueError(f"Duplicate field or unsupported type on line {number}: {row}")
        fields[name] = code
    if missing := CORE.keys() - fields.keys():
        raise ValueError(f"Missing fields: {sorted(missing)}")
    return fields


def generate(fields, count, seed, day):
    """Emit three waves so repeated updates reach the same order."""
    rng = random.Random(seed)
    sizes = [rng.randint(2, 200) * 100 for _ in range(count)]
    for wave in range(3):
        for index, size in enumerate(sizes):
            stamp = 34200000 + wave * count + index
            filled = (0, size // 4, size if index % 2 == 0 else size // 2)[wave]
            state = "New" if not wave else "Filled" if filled == size else "Working"
            values = {
                "date": day,
                "time": stamp,
                "id_server": 1,
                "id_target": index + 1,
                "state": state,
                "make": filled,
                "leave": size - filled,
                "size": size,
                "sym": ("NVDA", "HSBC", "AAPL")[index % 3],
                "side": ("buy", "sell")[index % 2],
            }
            # Unknown columns receive typed examples, without assuming business meaning.
            sample = {
                "d": day,
                "t": stamp,
                "i": rng.randrange(1000),
                "j": rng.randrange(100000),
                "s": f"S{index % 20}",
                "f": round(rng.random() * 100, 3),
                "b": rng.randrange(2),
            }
            yield {
                key: values[key]
                if key in KNOWN or (key, code) in {("size", "i"), ("sym", "s"), ("side", "s")}
                else sample[code]
                for key, code in fields.items()
            }


def millis(value):
    if str(value).isdigit():
        result = int(value)
    else:
        clock = time.fromisoformat(str(value))
        result = (
            (clock.hour * 60 + clock.minute) * 60 + clock.second
        ) * 1000 + clock.microsecond // 1000
    if not 0 <= result < 86400000:
        raise ValueError("Time outside trading date")
    return result


def replay(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    names = reader.fieldnames or []
    if not CORE.keys() <= set(names) or len(names) != len(set(names)):
        raise ValueError(f"Expected unique columns including {', '.join(CORE)}")
    for name in names:
        check_name(name)
    rows = []
    for number, row in enumerate(reader, 2):
        try:
            if None in row or None in row.values():
                raise ValueError("Column count differs from header")
            row["date"] = date.fromisoformat(row["date"]).isoformat()
            row["time"] = millis(row["time"])
            for key in ("id_server", "id_target"):
                row[key] = int(row[key])
                if not 0 < row[key] <= 2147483647:
                    raise ValueError("Invalid order key")
            for key in ("make", "leave"):
                if key in row:
                    row[key] = int(row[key]) if row[key] else None
        except ValueError as error:
            raise ValueError(f"Row {number}: {error}") from error
        rows.append(row)
    if not rows:
        raise ValueError("Empty replay")
    return rows


def prepare(db, fields):
    # Add missing columns only. Existing readers still select the original five fields.
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS target_state(
            seq INTEGER PRIMARY KEY, date TEXT NOT NULL, time INTEGER NOT NULL,
            id_server INTEGER NOT NULL, id_target INTEGER NOT NULL, state TEXT)""")
        existing = {r[1]: r[2] for r in db.execute("PRAGMA table_info(target_state)")}
        if not (CORE.keys() | {"seq"}) <= existing.keys():
            raise ValueError("Incompatible simulator database")
        for name, code in fields.items():
            check_name(name)
            if name not in existing:
                db.execute(f'ALTER TABLE target_state ADD COLUMN "{name}" {SQL[code]}')
        last = db.execute("SELECT max(id_target) FROM target_state").fetchone()[0]
        return max(1000, last or 0) + 1


def run(path, rows, repeat, batch, interval, fresh, stop, progress, fields=None, speed=None):
    """Commit each batch before reporting it. Interrupt waits promptly on Stop."""
    if (
        not rows
        or min(repeat, batch) < 1
        or interval < 0
        or (speed is not None and (not math.isfinite(speed) or speed <= 0))
    ):
        raise ValueError("Invalid run settings")
    fields = fields or {name: KNOWN.get(name, "s") for name in rows[0]}
    columns = ", ".join(f'"{k}"' for k in fields)
    insert = f"INSERT INTO target_state ({columns}) VALUES ({','.join('?' for _ in fields)})"
    path.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    total = 0
    with closing(sqlite3.connect(path)) as db:
        next_id = prepare(db, fields)
        for _ in range(repeat):
            # Keep one mapping per repeat, even when a lifecycle spans multiple commits.
            ids = {}
            for start in range(0, len(rows), batch):
                delay = interval / 1000
                if speed and start:
                    gap = rows[start]["time"] - rows[start - batch]["time"]
                    delay = max(0, gap) / (1000 * speed)
                if stop.is_set() or (total and stop.wait(delay)):
                    return
                pending = []
                for source in rows[start : start + batch]:
                    row = source.copy()
                    key = row["id_server"], row["id_target"]
                    if fresh:
                        if key not in ids:
                            if next_id > 2147483647:
                                raise OverflowError("No target IDs left")
                            ids[key] = next_id
                            next_id += 1
                        row["id_target"] = ids[key]
                    seen.add((key[0], row["id_target"]))
                    pending.append(tuple(row[k] for k in fields))
                with db:
                    db.executemany(insert, pending)
                total += len(pending)
                progress(total, len(seen))

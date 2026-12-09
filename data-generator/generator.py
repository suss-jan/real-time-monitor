"""Independent synthetic session generator. It never opens an existing database for writing."""
from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import random
import sqlite3
import time

SESSION_ID = "fictional-session-001"
START = datetime(2030, 1, 2, 9, 30, tzinfo=timezone.utc)
DURATION_SECONDS = 330 * 60
MARKETS = ("HK", "JP", "AU", "SG")
ALGORITHMS = ("VWAP", "TWAP", "Participation")
SCHEMA = Path(__file__).with_name("schema.sql")


def stamp(seconds: float) -> str:
    """Fixed-width UTC values preserve chronological order in text queries."""
    return (START + timedelta(seconds=seconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class SourceEvent:
    visible_second: int
    table: str
    values: tuple


INSERTS = {
    "target": "INSERT INTO target VALUES (?, ?, ?, ?, ?, ?, ?)",
    "expected_schedule": "INSERT INTO expected_schedule VALUES (?, ?, ?, ?)",
    "work_order": "INSERT INTO work_order VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    "target_metadata": "INSERT INTO target_metadata VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    "market_price": "INSERT INTO market_price VALUES (?, ?, ?, ?, ?, ?, ?)",
}


def make_events(order_count: int, seed: int = 42, enriched: bool = True) -> list[SourceEvent]:
    """Produce source facts in visibility order, including out-of-order event times."""
    if order_count < 1:
        raise ValueError("order_count must be positive")
    rng = random.Random(seed)
    events: list[SourceEvent] = []
    instruments: dict[tuple[str, str], float] = {}
    for i in range(order_count):
        target_id = f"DEMO-T-{i:06d}"
        symbol = f"FICTION-{i % 12:02d}"
        exchange = MARKETS[i % len(MARKETS)]
        algo = ALGORITHMS[i % len(ALGORITHMS)]
        side = "Buy" if i % 2 == 0 else "Sell"
        qty = rng.randint(5, 20) * 1000
        reference = 20.0 + (i % 12) * 3.0
        instruments[(symbol, exchange)] = reference
        events.append(SourceEvent(0, "target", (target_id, symbol, exchange, algo, side, qty, stamp(0))))
        if enriched:
            events.append(SourceEvent(0, "target_metadata", (
                target_id, "USD", reference, stamp(0), f"Fictional client {i % 6}",
                f"DEMO-ACCT-{i % 4}", "Agency", "Limit", reference,
                stamp(0), stamp(DURATION_SECONDS), 5.0, 20.0, 10.0, "Working",
            )))

        # Profiles are illustrative planned quantities, not implementations of execution algorithms.
        weights = (25, 15, 10, 20, 30) if algo == "VWAP" else (20, 20, 20, 20, 20)
        allocated = 0
        for j, weight in enumerate(weights):
            due = (30 + j * 60) * 60
            planned = qty - allocated if j == len(weights) - 1 else qty * weight // 100
            allocated += planned
            schedule_id = f"{target_id}-S{j}"
            events.append(SourceEvent(0, "expected_schedule", (schedule_id, target_id, stamp(due), planned)))

            # A subset remains short of the plan; others catch up after a deliberate delay.
            first_qty = planned // 2
            second_qty = planned - first_qty
            children = [(first_qty, due - 2), (second_qty, due + (480 if i % 4 == 0 else 5))]
            if i % 7 == 0:
                children = children[:1]
            for k, (child_qty, generated) in enumerate(children):
                # Separate generation from visibility; one child may be observed after a newer child.
                arrival = generated + (120 if i % 5 == 1 and k == 0 else 0)
                events.append(SourceEvent(arrival, "work_order", (
                    f"{schedule_id}-W{k}", target_id, schedule_id, child_qty,
                    round(reference * (1 + rng.uniform(-0.01, 0.01)), 4),
                    "New", stamp(generated), stamp(arrival),
                )))

    if enriched:
        for index, ((symbol, exchange), reference) in enumerate(sorted(instruments.items())):
            for tick, seconds in enumerate(range(0, DURATION_SECONDS + 1, 60)):
                movement = 0.035 * math.sin(tick / 12 + index)
                arrival = seconds + (75 if tick % 19 == 3 else 0)
                events.append(SourceEvent(arrival, "market_price", (
                    f"DEMO-P-{index}-{tick}", symbol, exchange, "USD",
                    stamp(seconds), stamp(arrival), round(reference * (1 + movement), 4),
                )))
    # Stable sort preserves parent-before-schedule insertion for equal visibility times.
    return sorted(events, key=lambda event: event.visible_second)


def create_database(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents accidental overwrite of any source file.
    with path.open("xb"):
        pass
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO source_clock VALUES (?, ?, 0)", (SESSION_ID, stamp(0)))
        conn.commit()
        return conn
    except BaseException:
        conn.close()
        raise


def apply_until(conn: sqlite3.Connection, events: list[SourceEvent], cursor: int, second: int) -> int:
    """Publish facts and the simulated clock atomically for a consistent reader snapshot."""
    with conn:
        while cursor < len(events) and events[cursor].visible_second <= second:
            event = events[cursor]
            conn.execute(INSERTS[event.table], event.values)
            cursor += 1
        conn.execute(
            "UPDATE source_clock SET as_of = ?, completed = ? WHERE session_id = ?",
            (stamp(second), int(cursor == len(events) and second >= DURATION_SECONDS), SESSION_ID),
        )
    return cursor


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="New database path; existing paths are refused")
    parser.add_argument("--orders", type=int, default=24)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mode", choices=("snapshot", "stream"), default="snapshot")
    parser.add_argument("--start-minutes", type=int, default=150)
    parser.add_argument("--speed", type=float, default=120.0, help="Simulated seconds per wall-clock second")
    parser.add_argument("--base-only", action="store_true", help="Leave optional metadata and price tables empty")
    args = parser.parse_args()
    if args.orders <= 0 or not 0 <= args.start_minutes <= 330 or not math.isfinite(args.speed) or args.speed <= 0:
        parser.error("positive orders/speed and start-minutes between 0 and 330 required")
    events = make_events(args.orders, args.seed, not args.base_only)
    with closing(create_database(args.db)) as conn:
        second = args.start_minutes * 60
        cursor = apply_until(conn, events, 0, second)
        print(f"Created independent synthetic database: {args.db}; {cursor} facts visible at {stamp(second)}", flush=True)
        if args.mode == "stream":
            started = time.monotonic()
            initial = second
            stop = max(DURATION_SECONDS, events[-1].visible_second)
            while second < stop:
                time.sleep(0.1)
                second = min(stop, initial + int((time.monotonic() - started) * args.speed))
                cursor = apply_until(conn, events, cursor, second)
            print(f"Simulation finished; {cursor} facts visible", flush=True)


if __name__ == "__main__":
    main()

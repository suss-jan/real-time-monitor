"""Continuous rate-controlled synthetic source. Edit config.yaml, then run this file."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import math
import os
import signal
import time
import uuid

from config import Config, load_config
from scheduler import Scheduler, stamp
from storage import prepare_database, writer_lock

CONFIG = Path(__file__).with_name("config.yaml")


def allocation(rate: int, start_ms: int, end_ms: int) -> int:
    """Integer pacing retains fractional capacity across batches, without unbounded catch-up."""
    return rate * end_ms // 1000 - rate * start_ms // 1000


class Simulation:
    def __init__(self, config: Config, conn, session: str):
        self.config, self.conn, self.session = config, conn, session
        self.scheduler = Scheduler(config)
        self.generated = self.committed = self.requested = 0
        self.last_quote_ms = -config.market_data.interval_ms
        self.quote_tick = 0

    def tick(self, elapsed: int, previous: int, now: datetime, initial: bool = False):
        c = self.config
        count = c.targets.initial_count if initial else allocation(c.targets.arrivals_per_second, previous, elapsed)
        targets, schedules, metadata = self.scheduler.create_targets(count, elapsed, now)
        budget = 0 if initial else allocation(c.workorders.target_rate_per_second, previous, elapsed)
        self.requested += budget
        self.generated += self.scheduler.generate(budget, elapsed, now)
        children = self.scheduler.collect_visible(elapsed, now)
        quotes = []
        if c.market_data.enabled and elapsed - self.last_quote_ms >= c.market_data.interval_ms:
            for i in range(12):
                price = round((20+i*3)*(1+.035*math.sin(self.quote_tick/12+i)),4)
                quotes.append((f"DEMO-P-{self.quote_tick}-{i}", f"FICTION-{i:02d}",
                               ("HK","JP","AU","SG")[i%4], "USD", stamp(now), stamp(now), price))
            self.last_quote_ms = elapsed
            self.quote_tick += 1
        # Atomic facts + source clock. On failure abort the run rather than reuse a mutated heap.
        with self.conn:
            self.conn.executemany("INSERT INTO target VALUES (?,?,?,?,?,?,?)", targets)
            self.conn.executemany("INSERT INTO expected_schedule VALUES (?,?,?,?)", schedules)
            self.conn.executemany("INSERT INTO target_metadata VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", metadata)
            self.conn.executemany("INSERT INTO work_order VALUES (?,?,?,?,?,?,?,?)", children)
            self.conn.executemany("INSERT INTO market_price VALUES (?,?,?,?,?,?,?)", quotes)
            self.conn.execute("UPDATE source_clock SET as_of=? WHERE session_id=?", (stamp(now), self.session))
        self.committed += len(children)
        return len(children)

    def finish(self):
        with self.conn:
            self.conn.execute("UPDATE source_clock SET completed=1 WHERE session_id=?", (self.session,))


def run(config_path: Path):
    c = load_config(config_path)
    demand = (c.targets.arrivals_per_second * c.schedule.points_per_target *
              c.workorders.children_per_schedule * (1 - c.workorders.missing_probability))
    if demand > c.workorders.target_rate_per_second:
        print(f'WARNING: scheduled child demand ~{demand:.0f}/s exceeds generation budget '
              f'{c.workorders.target_rate_per_second}/s; backlog and widespread late alerts expected.', flush=True)
    # Resolve relative to YAML, independent of launch directory.
    path = Path(os.path.abspath(config_path.parent / c.database.path))
    session = "fictional-session-" + uuid.uuid4().hex
    with writer_lock(path):
        with closing(prepare_database(path, c.database.reset_existing, session, stamp(datetime.now(timezone.utc)))) as conn:
            sim = Simulation(c, conn, session)
            sim.tick(0, 0, datetime.now(timezone.utc), initial=True)
            print(f"Source ready: {path} | session {session}", flush=True)
            step = c.simulation.batch_interval_ms
            started = time.monotonic()
            report_at = started
            report_count = 0
            elapsed = 0
            try:
                while not c.simulation.duration_seconds or elapsed < c.simulation.duration_seconds*1000:
                    next_tick = elapsed + step
                    wait = started + next_tick/1000 - time.monotonic()
                    if wait > 0:
                        time.sleep(wait)
                    elif wait < -1:
                        raise RuntimeError("Simulator is more than one second behind requested pacing")
                    sim.tick(next_tick, elapsed, datetime.now(timezone.utc))
                    elapsed = next_tick
                    now = time.monotonic()
                    if now-report_at >= c.logging.report_interval_seconds:
                        print(f"Committed {(sim.committed-report_count)/(now-report_at):.1f} WorkOrders/s; "
                              f"requested={sim.requested} generated={sim.generated} committed={sim.committed} "
                              f"targets={sim.scheduler.target_count} pending={len(sim.scheduler.pending)} "
                              f"visibility_pending={len(sim.scheduler.visible)}", flush=True)
                        report_at, report_count = now, sim.committed
            except KeyboardInterrupt:
                print("Stopped by user", flush=True)
            sim.finish()
            print(f"Finished: requested={sim.requested}, generated={sim.generated}, committed={sim.committed}, "
                  f"omitted={sim.scheduler.omitted}, pending={len(sim.scheduler.pending)}, "
                  f"visibility_pending={len(sim.scheduler.visible)}", flush=True)


if __name__ == "__main__":
    def interrupt(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, interrupt)
    run(Path(os.environ.get("SIMULATOR_CONFIG", CONFIG)).absolute())

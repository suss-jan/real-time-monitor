"""Generate fictional targets and child-generation tasks using a due-time min-heap."""
from datetime import datetime, timedelta
from dataclasses import dataclass
import heapq
import random
from config import Config


def stamp(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def split_quantity(quantity: int, count: int) -> list[int]:
    base, extra = divmod(quantity, count)
    return [base + (i < extra) for i in range(count)]


@dataclass(frozen=True)
class Child:
    id: str
    target: str
    schedule: str
    quantity: int
    price: float


class Scheduler:
    def __init__(self, config: Config):
        self.config = config
        self.random = random.Random(config.simulation.seed)
        self.pending: list[tuple[int, int, Child]] = []
        self.visible: list[tuple[int, int, Child, str]] = []
        self.target_count = 0
        self.sequence = 0
        self.omitted = 0

    def create_targets(self, count: int, elapsed: int, now: datetime):
        c = self.config
        targets, schedules, metadata = [], [], []
        for _ in range(count):
            i = self.target_count
            self.target_count += 1
            target = f"DEMO-T-{i:06d}"
            symbol = f"FICTION-{i % 12:02d}"
            exchange = ("HK", "JP", "AU", "SG")[i % 4]
            price = 20 + i % 12 * 3
            quantity = self.random.randint(c.targets.min_quantity, c.targets.max_quantity)
            targets.append((target, symbol, exchange, ("VWAP", "TWAP", "Participation")[i % 3],
                            ("Buy", "Sell")[i % 2], quantity, stamp(now)))
            if c.market_data.enabled:
                metadata.append((target, "USD", price, stamp(now), "Fictional", "DEMO-ACCOUNT",
                                 "Agency", "Limit", price, stamp(now),
                                 stamp(now + timedelta(milliseconds=c.schedule.points_per_target*c.schedule.interval_ms)),
                                 None, None, None, "Working"))
            for j, planned in enumerate(split_quantity(quantity, c.schedule.points_per_target)):
                schedule = f"{target}-S{j}"
                offset = (j+1)*c.schedule.interval_ms
                schedules.append((schedule, target, stamp(now + timedelta(milliseconds=offset)), planned))
                for k, qty in enumerate(split_quantity(planned, c.workorders.children_per_schedule)):
                    if self.random.random() < c.workorders.missing_probability:
                        self.omitted += 1
                        continue
                    if self.random.random() < c.workorders.late_probability:
                        deviation = self.random.randint(1, c.workorders.late_max_ms)
                    else:
                        deviation = -self.random.randint(0, c.workorders.early_max_ms)
                    eligible = elapsed + max(0, offset + deviation)
                    self.sequence += 1
                    child = Child(f"{schedule}-W{k}", target, schedule, qty,
                                  round(price * (1 + self.random.uniform(-.01,.01)),4))
                    heapq.heappush(self.pending, (eligible, self.sequence, child))
        return targets, schedules, metadata

    def generate(self, budget: int, elapsed: int, now: datetime) -> int:
        emitted = 0
        while emitted < budget and self.pending and self.pending[0][0] <= elapsed:
            _, sequence, child = heapq.heappop(self.pending)
            delay = self.random.randint(0, self.config.workorders.visibility_delay_ms)
            heapq.heappush(self.visible, (elapsed+delay, sequence, child, stamp(now)))
            emitted += 1
        return emitted

    def collect_visible(self, elapsed: int, now: datetime):
        rows = []
        while self.visible and self.visible[0][0] <= elapsed:
            _, _, child, generated = heapq.heappop(self.visible)
            rows.append((child.id, child.target, child.schedule, child.quantity, child.price,
                         "New", generated, stamp(now)))
        return rows

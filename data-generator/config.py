"""Load and validate the independent simulator's single YAML configuration."""
from dataclasses import dataclass
from pathlib import Path
import math
import yaml


@dataclass(frozen=True)
class Database:
    path: str = "../demo.db"
    reset_existing: bool = True

@dataclass(frozen=True)
class Simulation:
    seed: int = 42
    duration_seconds: int = 120  # zero means run until interrupted
    batch_interval_ms: int = 100

@dataclass(frozen=True)
class Targets:
    initial_count: int = 100
    arrivals_per_second: int = 10
    min_quantity: int = 10000
    max_quantity: int = 100000

@dataclass(frozen=True)
class Schedule:
    points_per_target: int = 10
    interval_ms: int = 1000

@dataclass(frozen=True)
class WorkOrders:
    target_rate_per_second: int = 150
    children_per_schedule: int = 2
    early_max_ms: int = 100
    late_probability: float = .1
    late_max_ms: int = 3000
    missing_probability: float = .02
    visibility_delay_ms: int = 100

@dataclass(frozen=True)
class MarketData:
    enabled: bool = False
    interval_ms: int = 1000

@dataclass(frozen=True)
class Logging:
    report_interval_seconds: int = 1

@dataclass(frozen=True)
class Config:
    database: Database
    simulation: Simulation
    targets: Targets
    schedule: Schedule
    workorders: WorkOrders
    market_data: MarketData
    logging: Logging


def load_config(path: Path) -> Config:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    sections = {"database": Database, "simulation": Simulation, "targets": Targets,
                "schedule": Schedule, "workorders": WorkOrders, "market_data": MarketData, "logging": Logging}
    if not isinstance(raw, dict) or raw.keys() - sections.keys():
        raise ValueError("Unknown or invalid configuration section")
    c = Config(**{key: cls(**raw.get(key, {})) for key, cls in sections.items()})
    if not isinstance(c.database.path, str) or not c.database.path.strip():
        raise ValueError("database.path must be nonempty")
    if type(c.database.reset_existing) is not bool or type(c.market_data.enabled) is not bool:
        raise ValueError("Boolean settings must be true or false")
    positive = [c.simulation.batch_interval_ms, c.targets.min_quantity, c.targets.max_quantity,
                c.schedule.points_per_target, c.schedule.interval_ms, c.workorders.children_per_schedule,
                c.market_data.interval_ms, c.logging.report_interval_seconds]
    nonnegative = [c.simulation.seed, c.simulation.duration_seconds, c.targets.initial_count,
                   c.targets.arrivals_per_second, c.workorders.target_rate_per_second,
                   c.workorders.early_max_ms, c.workorders.late_max_ms, c.workorders.visibility_delay_ms]
    if any(type(v) is not int or v <= 0 for v in positive) or any(type(v) is not int or v < 0 for v in nonnegative):
        raise ValueError("Integer settings must be within their positive/nonnegative ranges")
    for v in (c.workorders.late_probability, c.workorders.missing_probability):
        if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1:
            raise ValueError("Probabilities must be between zero and one")
    if c.targets.min_quantity < c.schedule.points_per_target * c.workorders.children_per_schedule:
        raise ValueError("Minimum parent quantity must support positive quantities for all children")
    if c.targets.max_quantity < c.targets.min_quantity:
        raise ValueError("max_quantity must be >= min_quantity")
    if c.simulation.batch_interval_ms > 1000:
        raise ValueError("batch_interval_ms must be <= 1000")
    if c.simulation.duration_seconds and c.simulation.duration_seconds * 1000 % c.simulation.batch_interval_ms:
        raise ValueError("duration must be divisible into whole batches")
    if c.workorders.late_probability and c.workorders.late_max_ms == 0:
        raise ValueError("late_max_ms must be positive when lateness is enabled")
    return c

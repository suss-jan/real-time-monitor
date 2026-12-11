"""Shared paths, simulated rates (work orders/minute), and local ports."""
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
SCHEMA = (HERE / "schema.sql").read_text()
STACKS = ("python-ws", "dotnet-ws", "dotnet-signalr")
RATES = {"normal": 1000, "high": 2000, "peak": 5000, "burst": 10000}
MARKET_OPEN = "market_open"
PROFILES = (*RATES, MARKET_OPEN)
MARKET_RATES = (5000, 3000, 1000, 2000, 4000, 2000, 5000)
MARKET_BURST_COUNT = 10_000
MARKET_BURST_MS = 1000
STEP = 100  # simulated milliseconds per source transaction
PORT = 5080
UI = 5188

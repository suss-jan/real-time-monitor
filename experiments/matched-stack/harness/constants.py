"""Shared paths, simulated rates (work orders/minute), and local ports."""
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
SCHEMA = (HERE / "schema.sql").read_text()
STACKS = ("python-ws", "dotnet-ws", "dotnet-signalr")
RATES = {"normal": 1000, "high": 2000, "peak": 5000, "burst": 10000}
STEP = 100  # simulated milliseconds per source transaction
PORT = 5080
UI = 5188

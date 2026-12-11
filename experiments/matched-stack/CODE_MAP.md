# Code map — follow one trial

```text
run.py
  harness/config.py       TOML / CLI settings
  harness/workload.py     one fixture per seed and profile
  harness/validation.py   independent expected results
  harness/trial.py        one complete backend/browser trial
    harness/database.py   SQLite source creation and writes
    harness/backend.py    backend command, readiness, snapshot
    harness/clients.py    lightweight WebSocket / SignalR consumers
    harness/clock.py      clock-offset evidence
    harness/metrics.py    per-client latency and correctness
    harness/failures.py   failure phases and incomplete evidence
  report.py              offline report and optional live viewer
```

Backend: Python `app.py` and .NET `Program.cs` handle ingestion and publication; their respective engine files handle cached quantities, corrections, pending observations and alert transitions. The shared frontend `frontend/benchmarks/matched/main.jsx` receives revisioned deltas and verifies visible AG Grid cells. It does not compute business rules.

Parity (`parity.py`) is independent of SQLite and network transport: identical pre-mapped batches, two engines, brute-force oracle; only Apply is timed. Live timing remains T1 (commit to mapped), T2 (Apply), T3 (ready to received), T4 (received to verified visible DOM). Rates are **work orders per minute**, not per second.

Each live trial creates its own `source.db`. The run prints the absolute results directory and SQLite path. All three stacks run sequentially with the same fixture hash.

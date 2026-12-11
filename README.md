# Matched-stack benchmark (test-only branch)

This branch contains only the independent synthetic comparison of Python/FastAPI WebSocket, .NET WebSocket, and .NET SignalR, with one shared React/AG Grid browser probe. The reference application remains on its own branches. No company data is included.

## Market-open benchmark — one-slide methodology

**Objective:** Compare near-real-time algorithmic order-generation monitoring under an opening surge and fluctuating load.

| Test setup | Configuration |
|---|---|
| Stacks | Python / FastAPI WebSocket · C# / ASP.NET Core WebSocket · C# / SignalR |
| Workload | 10,000 additional work orders in the first second; background rate varies linearly at five-minute intervals: 5k → 3k → 1k → 2k → 4k → 2k → 5k/min |
| Volume & duration | 95,000 measured work orders; 20 s warm-up; one 30 min run per stack |
| Controls | Same seeded fixture, fresh SQLite WAL database, same machine, same React / AG Grid; 30 sessions (1 browser + 29 lightweight clients) |
| Order model | ~20 work orders per target; 10% of target groups delayed by 500–1,500 ms |

**Backend processing (identical logic)**

- **Observe:** Read target orders, expected schedules and generated work orders using incremental row-ID polling (100 ms delay); full reconciliation every 30 s.
- **Calculate:** Validate/deduplicate records; maintain in-memory target state and due-time min-heap. Aggregate cumulative expected/generated quantities and distinct work-order counts per target.
- **Evaluate:** Shortfall = 100 × (expected − generated) / target quantity; open alert at ≥10 percentage points, clear below threshold.
- **Publish:** Construct snapshot and changed-row/alert Delta; broadcast revisions through a bounded 64-message FIFO; AG Grid applies 25 ms batched transactions.

**Measurement & validation**

T1: commit → mapped data · T2: validation, calculation, alerts and projection · T3: Delta ready → client receipt · T4: receipt → verified DOM update · E2E: commit → DOM update.

Report P50/P95/P99/max (worst available client percentile where applicable), CPU, peak RSS, opening-cohort completion and minute-level latency/queue depth. Validate exact order counts, no missing IDs/revision gaps, expected rows and alert transitions against an independent oracle.

*One run per stack; P50 is the within-run median, not a median across repetitions. Synthetic schedule-adherence monitoring, not actual fills or execution quality.*

## Start here

1. First setup (requires uv): `python experiments/matched-stack/bootstrap.py --run smoke --install` (approved dependencies only).
2. Open the absolute output directory printed by the script.
3. After build/setup, change the TOML preset and run directly:
   `uv run --locked python experiments/matched-stack/run.py --config experiments/matched-stack/smoke.toml`.
   Use `market_open.toml` for the 30-minute market-open replay or `benchmark.toml` for the 36-trial plan. uv manages the project-local `.venv`; no manual activation.
4. For calculation equivalence only: run `parity.py --output <new-directory>` after the .NET Release build.

Python dependencies have minimum versions in `pyproject.toml`; `uv sync` creates `uv.lock` on first approved resolution. Retain that lock and use `uv sync --locked` / `uv run --locked` for comparable repeated runs. Do not upgrade dependencies during a comparison. The initial lock is not pre-generated in this revision.

Read [benchmark README](experiments/matched-stack/README.md), [portable setup](experiments/matched-stack/BOOTSTRAP.md), and [code map](experiments/matched-stack/CODE_MAP.md).

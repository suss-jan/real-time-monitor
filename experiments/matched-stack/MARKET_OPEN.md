# Market-open replay — methodology and backend briefing

## What is being compared?

Python/FastAPI native WebSocket, C#/ASP.NET Core native WebSocket and C#/ASP.NET Core SignalR execute the same schedule-adherence monitoring workload, with the same React / AG Grid probe. This is not an exchange simulator, an execution algorithm, fill processing or VWAP evaluation.

- **Inputs:** target orders (parent ID and total quantity), expected schedules (parent ID, due time, quantity) and generated work orders (parent ID, timestamp, quantity), plus the synthetic source clock.
- **Observe:** one read-only SQLite WAL transaction reads the clock and three source tables with per-table row-ID cursors; full reconciliation every 30 seconds, 100 ms delay *after* each completed poll/enqueue, not fixed 100 ms sampling.
- **Calculate:** validate identity/positive quantities and monotonic clock; deduplicate observations and replace corrections; maintain per-parent state and due-time min-heap. Sum due scheduled quantities and due generated work-order quantities; count distinct observed work orders; compute shortfall = 100 × (expected − generated) / target quantity. Undefined shortfall when expected is zero. Alert opens at ≥10 percentage points, clears below threshold. Only transitions are emitted.
- **Publish:** construct the current snapshot and one revisioned Delta per poll, including changed rows, alert transitions and new child IDs. A 64-message bounded FIFO separates ingestion from publication. Broadcast to all connected sessions. Shared React / AG Grid uses stable row IDs and 25 ms async grid batching. T4 measures verified DOM updates, not physical display paint.

## Workload

One deterministic fixture (seed 42) replayed sequentially on all three stacks. 30 sessions = 29 lightweight clients and one Chromium browser. 20 s warm-up at 1,000 work orders/min; then 30 minutes measured. At 09:00 inject an additional 10,000 **work orders** evenly across ten 100 ms source transactions in the first second. Background arrival rate is linearly interpolated between 09:00 / 09:05 / 09:10 / 09:15 / 09:20 / 09:25 / 09:30 knots of 5,000 / 3,000 / 1,000 / 2,000 / 4,000 / 2,000 / 5,000 work orders per minute. 85,000 background + 10,000 opening = 95,000 measured work orders. Parent and schedule records are additional; approximately 20 work orders per parent. 10% of parent groups have delayed generation (500–1,500 ms), so some expected schedules are visible before market open. All clients connect before measured arrivals. Synthetic profile, not observed market data. No extra source recovery phase: drain and verify after the measured window.

## Metrics

T1 source commit return → mapped facts (includes polling); T2 validation/cache/calculations/alert/snapshot/Delta; T3 Delta ready → client receipt; T4 raw receive → verified DOM revision; E2E source commit return → correlated DOM revision. P50/P95/P99/max per run; client metrics use worst available client percentile (browser-only metrics use actual browsers). With one run per stack, no repeated-run median. CPU % of one logical core; sampled peak RSS MiB; source writer lag; sampled queue depth. Opening cohort completion measured from scheduled opening to last commit / all mapped / all clients receiving all marked opening IDs. This is not a claim of sustained recovery or every child being visible. Minute charts show changing latency, CPU/RSS and queue. Cross-clock comparison requires existing clock diagnostics. Correctness gates remain: exact offered child count, no missing IDs or revision gaps, independent row and observable alert-transition validation, final snapshot, no unexpected backend failures, browser render evidence.

The long-profile oracle retains sparse independently recomputed per-parent row histories rather than every full snapshot, and lightweight sessions share only identical decoded evidence; each session retains its own receipt times and revision checks. Raw per-client latency arrays are disabled by default for the long preset; backend.json, per-client distributions, opening and minute metrics, one-second resource observations and fixture remain in the reports.

## Run

From the extracted root:
```sh
uv run --locked python experiments/matched-stack/run.py --config experiments/matched-stack/market_open.toml
```
Or use the standalone bootstrap with `--run market-open --install` for initial setup. For a quick scaled integration check, `--run market-open-smoke` (1,000 opening work orders, six seconds measured) is not a performance substitute for the full profile. Open the generated report.html. Existing peak and full matrix presets remain unchanged. Run on the same idle, approved machine; no actual order data.

## Clock handling
Browser-to-host offset is calibrated locally by round-trip probes before/during/after replay (every five seconds, including warmup). Interpolate only within accepted brackets; reject RTT above 5 ms, gaps above 15 s and abrupt shifts outside local allowance (1 ms + 200 ppm). Host wall-clock steps are diagnosed separately against a monotonic timer. Browser cross-clock charts require usable calibration; T1 does not depend on browser offset. Same-browser T4 duration is not offset-corrected. Host jumps invalidate epoch-window comparisons; no negative latency clamping. These estimates are not guarantees of sub-millisecond precision. Rerun old reports under the new measurement revision.

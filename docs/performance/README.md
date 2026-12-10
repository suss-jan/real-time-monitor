# Benchmark setup — independent synthetic application

Run from repository root. Requires uv and Python 3.11+, .NET 10 SDK and Node 22.12+.

```sh
uv run python run.py setup
uv run python run.py benchmark smoke
uv run python run.py benchmark standard
uv run python run.py benchmark stress
uv run python run.py microbenchmark
# Optional Chromium DOM probe (install Chromium once in frontend first):
uv run python run.py benchmark browser
```

Stop any running stack first. The load harness uses a fresh isolated DB in benchmark-results, starts the real continuous generator, Release backend and real SignalR clients, waits for warmup, measures a fixed window and captures a drain interval. It does not overwrite demo.db or change the application's YAML. Edit benchmarks/profiles.yaml for independent workloads. Results include configuration, commit and runtime versions, raw measurements, client observations and logs. Do not compare shared CI runner times to a workstation or claim production capacity.

## Measurement
- Requested rate vs actual committed WorkOrders per second, windowed by source available_at (pre-commit batch timestamp, not exact commit timestamp).
- Each client subscribes before requesting snapshot, ignores duplicate revisions, tracks revision gaps and records the first observed WorkOrder ID. Full detail replacements are deduplicated by ID. Join received IDs against source records in the measured window. P50/P95/P99/max of approximate source-visibility-to-SignalR-receipt time. One host clock; not browser rendering latency.
- Payload bytes are JSON reserialization estimates, not wire bytes. Alert updates are counts, not end-to-end alert history audit. A reconnect/gap or missing measured child fails the correctness check; no latency threshold yet.
- Opt-in API MeterListener records source query, apply, enqueue and publication durations, read/changed row counters, failed publications, queue depth, working set, cumulative GC allocations/collections. Capture adds overhead; memory and queue sampled each second. Cumulative allocation/GC counters report the change between the first and last samples (approximate window). The source-rows/committed-child ratio includes schedules and parents, so is not a pure duplicate count. Results are bounded by the collector sample limit.
- BenchmarkDotNet compares current-clock cached quantity reads against equivalent full sums and measures schedule evaluation, heartbeats and actual same-ID corrections. The Dry CI run is execution verification only; use full runs locally. Full historical backend A/B comparison still requires a compatible benchmark adapter for the older contract; do not claim before/after end-to-end speedup from these tests.
- The optional browser profile runs the production-built frontend via Vite preview and samples actual new parent rows becoming visible in AG Grid, using Playwright requestAnimationFrame polling and matching target creation timestamps. This is a limited source-to-DOM observation, not precise GPU paint or WorkOrder/alert rendering latency. The browser probe has its own observation window and runs concurrently with the SignalR load. Install Chromium once using cd frontend && npx playwright install chromium. Slow-consumer injection, dedicated alert history and long-duration load profiles are future benchmark extensions. No live trading data or real endpoints.

## Interpretation
Check correctness and achieved rate first; an undersupplied writer does not establish backend capacity. Then inspect query vs apply vs publish timing and queue buildup. The SQLite adapter now reads only newly appended rows on normal polls. The initial read and periodic full reconciliation remain intentionally separate. Compare monitor.source.incremental.rows and monitor.source.full.rows; source records include all fact types, not only WorkOrders. Increasing session size still increases reconciliation and read-model work. Tune only measured bottlenecks. CI smoke results are for reproducibility, not performance gates.

## Permanent results and decision log
See [PERFORMANCE.md](PERFORMANCE.md) for the evidence, before/after comparisons and ordered next experiments. Preserve selected JSON reports in results/; do not commit raw databases or large logs. Python and uv are development tooling only.

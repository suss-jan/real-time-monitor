# Matched backend benchmark

**Test-only branch.** Market-open replay: `uv run --locked python experiments/matched-stack/run.py --config experiments/matched-stack/market_open.toml` (one 30-minute run per stack, 90 minutes total measurement). See [MARKET_OPEN.md](MARKET_OPEN.md) for the exact workload and backend briefing. Use `market_open_smoke.toml` only for short integration validation.

 Start with [the code map](CODE_MAP.md). After setup, use `uv run --locked python experiments/matched-stack/run.py --config experiments/matched-stack/smoke.toml` for three trials or `--config experiments/matched-stack/benchmark.toml` for 36 trials. CLI flags override TOML settings. The old CLI commands below remain supported; the old 72-trial example intentionally compares both 20 and 30 sessions. No Git is required in an extracted bundle with its manifest.

Three stacks: Python/FastAPI native WebSocket; .NET minimal host native WebSocket; same .NET host and engine using SignalR. Run sequentially on one machine. A single workload fixture is generated and stored per case and repetition with SHA-256; every stack replays it into a fresh WAL SQLite DB. No external source required.

## Local execution (macOS / Linux)

Prerequisites: .NET 10 SDK, Node 22.12+, Python 3.11 or newer, uv, Git, permission to install dependencies, sufficient free RAM/disk. On a Mac, use native ARM64 runtimes consistently; keep power/thermal conditions stable, close heavy applications, and compare only runs on the same machine. Windows graceful shutdown/metrics export not yet verified. Use an approved environment and do not import actual source data.

From a local checkout of this branch:

```bash
uv sync
uv run --locked python -m playwright install chromium
bash experiments/matched-stack/build.sh
uv run --locked python experiments/matched-stack/test_fixture.py
```

Quick sanity run (three stacks, 30 sessions, one real browser, 500 measured WorkOrders per stack):
```bash
uv run --locked python experiments/matched-stack/run.py --profiles peak --sessions 30 --repetitions 1 --warmup 3 --seconds 6 --browsers 1
```

Full plan (72 trials; roughly two hours or longer depending on machine, browser startup and recovery phases):
```bash
uv run --locked python experiments/matched-stack/run.py --profiles normal high peak burst --sessions 20 30 --repetitions 3 --seed 42 --warmup 20 --seconds 60 --recovery 60 --poll-ms 100 --browsers 1
```

Use `--browsers 2` for two independent Chromium contexts and the remaining lightweight consumers; total connected sessions stays constant. Use `--poll-ms 50` for a separate paired experiment. Use `--exception-rate 0` for an all-on-time workload, or a higher probability for exception-heavy generation. Use a separate output directory for each run. The script rejects existing output directories and does not modify the application's demo DB. Ports 5080 and 5188 must be free. On Linux CI install Playwright system dependencies via `uv run --locked python -m playwright install --with-deps chromium`.

Output: `benchmark-results/matched-<timestamp>/summary.json`, per-trial report, backend metric samples/log, fixture and source DB. SHA-256 fingerprint and seed recorded in reports. A nonzero exit means at least one correctness gate failed or the runner encountered an error; do not use failed trials for selection.

## Scope

This deliberately matched slice uses the same three-table source contract, integer business clock, per-minute cumulative allocation, exact child counts, deterministic quantities and parent-level lateness clusters, one schedule point per child, 20 children per parent (last group can be shorter), global due heap, identity dictionaries, correction replacement, 10 pp shortfall threshold, open/clear transitions, same snapshot and delta fields, bounded 64-message publication FIFO. It differs from the original full reference application: no optional enrichment, full order drill-down, historical queries, authentication or durable alert store. Identical React + AG Grid Community 32.3.3 probe retains all target rows, sorted with open alerts first and stable ID second. Like the reference blotter it uses stable row IDs, virtualized rows, 34 px rows/headers, disabled row animation and 25 ms asynchronous transactions. The fixed 1280×900 browser viewport determines visible rows. Columns and interactions remain a matched subset, not full application UI parity.

All three stacks are compared sequentially and trial order rotates by repetition. Each repetition uses seed 42+r by default. The fixture itself is reused, not regenerated independently. All rates refer to measured child records; source facts also include parents and schedules. Warm-up 20 s, measurement 60 s; burst begins after high-rate warm-up and recovers at high rate for 60 s. Fixed 100 ms pacing and default 100 ms poll delay after work; full reconciliation every 30 s. Both engines use local monotonic timers for query and state-processing durations, epoch timestamps for cross-process measurements. Commit return is an approximation; signed negative samples are retained and counted. Clock stability and browser/client saturation require review. Browser epoch timestamps are calibrated to host epoch using nearby round-trip probes, not one global fixed offset.

## Timing and correctness

- T1: SQLite commit return → mapped batch returned; per child first occurrence.
- Query: SQL transaction, clock/cursor read, mapping; per poll.
- T2: validate, cache updates, due quantities, schedule rule, alert lifecycle, changed rows and snapshot/delta construction; per poll.
- T3: delta ready → wire receive; per revision per client. Includes FIFO, JSON serialization, protocol/transport. Browser SignalR uses a native WebSocket receive-time hook; inspect actual runtime support.
- T4: wire receive → verified AG Grid cells and matching React revision header after an asynchronous transaction; includes parse, state/store, grid batching, sorting, rendering and DOM commit (and any animation-frame retry). Next animation frame opportunity recorded separately, not physical screen paint. React may coalesce intermediate revisions; report received/rendered sample counts.
- End-to-end: source commit return → visible revision DOM commit for matched children in that revision. Does not prove every child is individually shown; the UI shows parent aggregates.
- Alert transition latency: independent fixture's last observable state transition before a poll → receipt of the matching net transition; DOM metric only where that target and state are visible in the verified grid viewport. Transitions entirely between polls are not guaranteed observed.
- CPU/RSS sampled for backend process, startup idle before load, peak sampled in measurement. Not a controlled heap allocation or warmed idle test.
- Client report: missing children, revision gaps, duplicate revisions, per-observed-tick open/clear transition validation against independent brute-force oracle, final snapshot quantity/state validation. Whole-session replay is tracked, but measurement-window child counts are the correctness gate. The harness compares observable net transitions, not all intermediate transitions between polls.
- Recovery/source failure, full UI, exact payload byte comparison, long soak, separate host clock calibration and production source adapters are not yet covered. Do not equate a smoke test with the full matrix.

See `docs/performance/MATCHED_STACK_PROTOCOL.md` for the test matrix and diagrams.

## Measurement audit (revision 2)

Before a full run, build Release and execute the exact-batch parity suite:

```bash
uv run --locked python experiments/matched-stack/parity.py --output benchmark-results/matched-parity-local
```

This compares every changed row, every snapshot, alert transition and newly observed child ID for three seeded fixtures and an explicit duplicate/correction/orphan fixture against an independent brute-force reference. Both engines receive the same pre-mapped batches; the Apply-only timer excludes input parsing, SQLite, transport and report serialization. Three warm-up replays precede one timed replay. This is a quick algorithm pilot, not a formal microbenchmark with confidence intervals.

Live measurement uses scheduled wall-clock window bounds, not just source ticks. Backend poll samples include elapsed start time, source clock, source fact counts, changed row counts, full-read flag and queue sample. Source/DOM latency uses the measured child cohort (including late receipt in drain); publication/render stages use deltas ready in the measurement window. Alert latency uses the source-onset cohort. Browser receipt uses a raw WebSocket event timestamp including for SignalR, with a mandatory hook. Browser probes before/during/after replay estimate a time-local offset. Reject probes above 5 ms RTT; interpolate between usable probes at most 15 s apart; flag jumps beyond local uncertainty and drift allowance. Host wall-clock steps are checked independently against monotonic time. No extrapolation; signed residuals remain; uncertainty is diagnostic, not proof of alignment. Byte counts are application text payload sizes (SignalR envelope included), not TCP/WS frame headers or compression. Browser frame aggregation may affect byte counts; compare the lightweight-client protocol counts for transport. Startup pre-client RSS and loaded warm-up-end RSS are distinct; neither is a warmed idle heap profile. The runner checks intermediate changed rows at every observed source tick per client, in addition to final state and net alert transitions. Render timing describes a correlated AG Grid revision, not a guarantee every row is visible or every revision is rendered. Compare only results produced by the same UI revision; the 25 ms transaction batching changes the T4 boundary relative to the old HTML table. See the [measurement specification](../../docs/performance/MEASUREMENT_SPECIFICATION.md).

## Results dashboard (offline and live)

Every run writes `report.html` after each trial and at exit. Open it in a browser (no network dependencies). Filters select workload, sessions, polling delay, seed and percentile; comparison bars summarize only complete passing three-stack groups with matching fixture hashes. Trial-level and correctness tables retain failures. Run with `--raw-samples` to retain compressed per-client raw latency arrays and with `--parity-report <path>` to embed controlled calculation parity results. Reports preserve the source data; no stage percentile summation.

Optional live viewer, two terminals (same repository and virtualenv):

```bash
# Terminal 1: start a read-only loopback viewer; directory can be absent initially.
uv run --locked python experiments/matched-stack/report.py --results benchmark-results/local-evaluation --serve
# Terminal 2: run benchmark using the same new output folder.
uv run --locked python experiments/matched-stack/run.py --monitor --raw-samples --output benchmark-results/local-evaluation
```

Open http://127.0.0.1:5190/ in Terminal 1's browser. The viewer reads atomically written summary/progress JSON every two seconds and shows current phase, completed trials, measured children and sampled backend RSS. Optional live sampling adds small observer overhead; leave it off for the final decision-grade run if minimizing observer effects is more important than watching progress. The viewer does not launch processes, create extra backend connections or expose arbitrary files. Stop it with Ctrl-C; the HTML report remains independently usable. Rebuild a report from an existing run with `uv run --locked python experiments/matched-stack/report.py --results <directory>`.

The standard-library report is separate from the timed engines; charts use median-of-trial-percentiles, not pooled sample percentiles. Application payload bytes exclude network framing. Planned-write-to-receipt latency records delays from the original planned deadline even if the writer slips; inspect it with writer lag and missing IDs. It is not an HdrHistogram coordinated-omission correction. Existing measurement caveats remain: local elapsed timers are monotonic; cross-process epoch timing still requires calibration; the custom Apply-only test is not BenchmarkDotNet/pyperf; source SQLite and browser work are measured separately.

When live sampling is enabled, per-trial `live-samples.json` retains approximate one-second RSS, process CPU, committed children, writer lag and publication P95 from one existing lightweight session; the viewer shows these during the current trial. The live P95 is a small-window diagnostic, not the final worst-client percentile. The offline report includes planned-arrival-to-receipt latency as a separate metric.

The comparison grid uses three chart cards per row on desktop, two on narrower screens and one on mobile. Stack names and numeric labels sit above each full-width horizontal bar. The browser smoke test checks these responsive column counts and bar-track width. This is presentation-only; measurement values and aggregation are unchanged.

## Compact .NET observation cache

Starting with the compact-cache revision, C# retains `readonly record struct Observation(int At,long Qty)` directly in its per-target dictionaries instead of retaining full reference-type Fact objects. Identity remains in the dictionary keys and owner indexes. Incoming Fact records and pending entries, external DTOs, quantity rules, correction semantics, transport and the original baseline UI were unchanged by that cache optimisation; AG Grid is a separate subsequent change. Both .NET transport configurations use the compact cache. The conventional C# baseline is pinned at `ab16ce1f71b14d46143409ae60ba1cea0523844f`; do not overwrite its measured results. Run the existing parity suite and matched trials again to quantify the effect, without assuming RSS will decline. This is a single, targeted optimisation, not Native AOT, Span-based processing or a full memory-scaling profile.

The local benchmark hosts now accept a per-trial token-protected shutdown request on loopback for graceful metric export, avoiding Windows SIGTERM behaviour. Windows execution still requires local validation; Linux CI verifies the shared path. The standalone bootstrap can set a source revision when there is no Git checkout.

## Measurement revision 3 — failure and clock validity

The runner marks deliberate teardown via a per-trial authenticated loopback endpoint before closing clients. Both hosts record failure events with epoch and monotonic timestamps, operation, revision, transport, exception type and teardown/expected classification. Only a recognized publication disconnect with confirmed closed socket during marked teardown is expected; unknown errors, ingestion/serialization errors and timeouts remain failures. SignalR broadcast errors cannot prove per-client delivery; client receipt gates remain mandatory. The runner labels startup, warm-up, measurement, recovery, drain and teardown by timestamps; events and counts remain in JSON. A failed teardown marker fails correctness. Early startup aborts retain an incomplete trial even if its directory was not created.

CPU sampling starts at warm-up end (or trial start for zero warm-up), ends at the measurement boundary and uses elapsed monotonic seconds. Clock probes run before, during (first measured tick and every five seconds where no probe is outstanding) and after replay; missing endpoints, disjoint offset bounds or RTT above the diagnostic 5 ms limit prevent cross-clock ranking. This does not synchronize clocks or correct raw observations. Report charts exclude entire invalid matched groups for cross-clock metrics; trial values and signed samples remain visible. T2/T4 local durations are separate. Periodic probes add observer work. The 25 ms AG Grid T4 is not comparable to historical HTML-table T4. Both .NET modes disable unused configuration-reload watching to avoid the macOS startup stall. Python uses minimum requirements in pyproject.toml and an exact uv.lock generated by the first approved resolution; npm retains its committed lock. Keep the same Python lock across repeated tests and record resolved versions. Cross-platform availability still needs validation.

The earlier AG Grid CI run delivered the correct backend records but recorded zero verified renders. The revised probe disables implicit data-type renderers (notably boolean checkbox cells) and records mismatch diagnostics; the smoke must pass real cell verification before frontend results are used.

### Approved external Chromium (optional)

Set `MATCHED_CHROMIUM_EXECUTABLE` to the absolute path to an approved, installed Chromium executable before running the benchmark. All three browser entry points use the same override; the bootstrap skips Playwright's Chromium download when the executable exists. If unset, Playwright uses its bundled browser as before. The trial report records browser version and custom/bundled source, not the executable path. Browser compatibility and organizational approval must be verified locally; keep the same browser across candidates. Do not commit machine-specific paths.

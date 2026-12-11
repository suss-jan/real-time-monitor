# Measurement specification — three-stack benchmark, revision 2

## Experiments

1. Exact-batch correctness and calculation-only pilot: `parity.py` feeds both engines the same pre-mapped batch list. No database, web server, transport or browser. Three warm-up replays, fourth timed. Check every intermediate delta/snapshot against independent brute-force totals (floating values compared with tight tolerance); duplicate, correction, orphan, future-due and late observation fixture plus three seeded peak fixtures. The same .NET engine serves both transports.
2. Live sequential replay: one saved fixture and SHA-256 per case/repetition, fresh WAL databases, same batch cadence, selected transport, same machine, same 20/30 sessions, one shared React + AG Grid Community 32.3.3 UI (25 ms async transactions, full virtualized row model). Natural independent polling phases may yield different observed batch boundaries. Validate each observed tick against reference changed rows and net alerts, not identical live revision counts.
3. Full evaluation: 72 trials, 20 s warm-up, 60 s measure; 60 s burst recovery. Run smoke first. Separate longer soak, loaded-cache growth, cold startup, controlled network and production environment experiments.

## Timing instruments and boundaries

| Stage | Start | Stop | Instrument / sample unit |
|---|---|---|---|
| T1: source to mapped facts | replay SQLite transaction returns | source read returns mapped batch | runner Python time.time_ns and backend epoch ms; first receipt per measured child ID |
| Q: source query/mapping | before Source.read / Read | return from read | Python perf_counter_ns / .NET Stopwatch; per polling iteration |
| T2: calculation and projection | immediately before Engine.apply / Apply | method returns delta | Python perf_counter_ns / .NET Stopwatch; per iteration |
| T3: publication | delta ready immediately after Apply | raw message delivered to client callback before decode | backend epoch vs Python time.time_ns or browser performance.timeOrigin + performance.now; per client revision |
| T4: browser update | raw WebSocket message callback | After async grid transaction, matching React header and verified visible AG Grid cells | Chromium performance clock; includes parsing, store, 25 ms transaction batching, sorting, React/grid commit and any animation-frame retry; per rendered revision |
| End-to-end | source commit returns | correlated revision DOM commit | cross-process epoch; per measured child correlated to a rendered revision |
| Alert-specific | fixture's last observable net change onset commit | receipt / matching visible row DOM | cross-process epoch; observed transitions only |
| Frame opportunity | message receive | requestAnimationFrame callback | browser performance clock; not physical paint |

T2 includes ownership validation, identity lookups, record replacement, priority queue drain, due quantities, dirty Targets, shortfall and open/clear lifecycle, changed rows, snapshot and delta. No query, queue, serialization, transport or UI. T3 includes queue, scheduling, serialization and transport, not merely wire time. Native WebSocket and SignalR raw receive hook use same browser timestamp boundary; the hook must fire. The underlying browser clocks may quantize timestamps.

Python and .NET timers are native monotonic high-resolution elapsed timers (not equal clock units internally); convert both to milliseconds. Cross-process subtraction uses same-machine epoch clocks. Retain signed negative samples, browser clock-probe offset bounds before/after and source writer lag. Commit return approximates visibility: a concurrent reader could see committed rows before the writer returns. Browser clock probes support piecewise-linear local offset correction; uncertainty remains diagnostic, not precise synchronization. Report uncertainty; do not interpret sub-millisecond differences without a controlled repeated test. On separate hosts synchronize and quantify error first. Browser timing is verified DOM observation, not pixel paint. T4 differs from the prior HTML-table probe; do not pool or directly compare the two UI revisions.

## Measurement cohorts and fairness

- Same fixture bytes, seed, target/child quantities, due times, exceptions, source clock, database schema and replay cadence. Exact calculation experiment fixes observed batch boundaries. Live polling starts independently and may group different facts; record fact counts, changed rows, full vs incremental polls and actual poll count.
- Stage Q/T2: poll start in scheduled wall-clock window; excludes drain/idle polls even if source tick freezes. Stage T3/T4: delta ready within that window; report rendered coverage. T1/end-to-end: measured committed child cohort, allow receipt/render during drain. Alert onset cohort measured by source clock. These populations differ; never sum percentiles.
- Same one-writer engine design, due heap and business rule. Python retains tuple values; .NET typed facts. Equivalent functional output does not require byte-for-byte object layout. Native .NET WS no longer registers/resolves SignalR. Same .NET binary, conditional host registration. Compare all three stacks separately.
- Browser and lightweight clients capture received application payload bytes, excluding frame/TCP headers. SignalR adds envelope; browser coalesced messages may inflate per-delta byte count. Use lightweight clients for precise per-invocation text size. Network compression and framing are not measured.
- psutil measures OS process RSS and user/system CPU seconds, not language heap or browser memory. Pre-client startup baseline, loaded warm-up boundary, sampled peak; memory growth per fixed cache size and allocation/GC profiling remain separate follow-up tests. CPU nominal window approximation; sample boundaries documented.
- Use P50/P95/P99/max/n and negative count; compare same profile/concurrency/repetition/seed/transport. Worst client percentile not pooled. Render counts and child-to-render correlation coverage reported. No physical paint guarantee. Same-host client resource contention remains part of the experiment.

## Verification and limitations

The exact oracle fixes the prior gap where only final numeric rows were verified; live per-client intermediate changed rows are now checked at each observed tick. Source replay remains append-only; in-place corrections tested via direct engine fixture, not source adapter end-to-end. Intermediate transitions entirely between polls are not guaranteed observed. Timing overhead differs across runtime APIs; no claim of perfect measurement identity. Current smoke trial is not production acceptance or proof of maximum capacity. Dedicated recovery metrics, true warmed idle/cache-slope and GC profiles remain outstanding. Original full application and prior raw results unchanged.

## Revision 3 — audit corrections

See the matched-stack README for phase-aware failure journal, expected teardown disconnect contract, actual monotonic CPU denominator, before/during/after browser clock probes and matched-group clock-quality filtering. Missing probes are unavailable, not calibrated. The calibration accepts best-probe RTT and bound width ≤5 ms, gaps ≤15 s, and adjacent offset-bound separation within 1 ms plus 200 ppm elapsed drift allowance. Browser receipt and render timestamps are mapped to host epoch only for cross-clock metrics; T4 remains a same-browser duration. Independent host wall-versus-monotonic diagnostics reject abrupt steps. No extrapolation or negative-value clamping. The timing revision changes, not business calculation rules. Historical conventional-cache/HTML-table evidence remains separate.

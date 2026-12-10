# Benchmark tooling review and reporting

## Verified approach

| Tool / method | Status in this branch | Interpretation |
|---|---|---|
| BenchmarkDotNet / MemoryDiagnoser | Existing reference repository has a separate benchmark project; matched engine uses custom exact-batch parity runner | Good next step for runtime-specific CPU/allocation diagnostics; iteration statistics are not necessarily individual business-event latency |
| pyperf / pytest-benchmark | Not used by matched engine | Use pyperf or pytest-benchmark for repeated process-level Python microbenchmarking; timeit alone is not a latency distribution harness |
| HdrHistogram | Not integrated | Bounded memory and high dynamic range; configured precision; coordinated omission correction requires valid expected interval. Does not recover actual missing events |
| k6 / NBomber / Locust | Not used | Suitable external load tools; WebSocket support does not automatically implement SignalR hub semantics or source-clock/oracle validation |
| Playwright / browser Performance API | Used | Real browser DOM commit plus animation-frame opportunity; not physical pixel paint. CDP/long-task metrics not yet collected |
| Monotonic elapsed timers | Used for local query/Apply/T4 | Python perf_counter_ns; .NET Stopwatch; Chromium performance.now |
| Cross-process clocks | Partial | Same-host epoch timestamps with browser offset probes; not one proven monotonic clock domain across processes. Retain negative counts and uncertainty. Avoid interpreting tiny cross-process differences |
| Unified percentile computation | Used | One Python nearest-rank dist function, P50/P95/P99/max/n; raw optional gzip sample export, backend raw timing JSON |
| Independent replay and correctness | Used | Exact seeded input + SHA-256; open-loop scheduled replay, actual writes and writer lag; planned deadline to receipt includes writer delays; missing child IDs and oracle checks |
| Results report | Added | Offline HTML, optional read-only local live viewer and progress; matched seed filters, chart and table, raw export. No external service required |

## Why not replace the existing runner?

The replay is a server-push workload driven by a source database, not a client-request throughput test. A general load tool can provide connections and latency recording but must still be integrated with deterministic source generation, per-event identities, SignalR framing, poll-time oracle and the browser probe. Keep one orchestrator and post-processing contract. Introduce standard microbenchmarks and bounded histograms as separate controlled experiments instead of mixing different tool outputs as if they were equivalent. Collect raw events off the timed backend when practical. A histogram alone does not remove instrumentation overhead or coordinated omission; a paced source, planned-vs-actual timing, backpressure accounting and missing-event checks are critical.

## Report usage

See [README](../../experiments/matched-stack/README.md). A report is generated after each trial and at exit, with optional live sampling. The report serves median of completed trial-level percentiles for complete paired groups; tables provide per-trial values and correctness. Do not confuse this with percentile of a pooled distribution or aggregate a failed/incomplete pair. Filter on identical workload and session configuration.

## References

- [BenchmarkDotNet statistics](https://benchmarkdotnet.org/articles/features/statistics.html), [diagnosers](https://benchmarkdotnet.org/articles/configs/diagnosers.html)
- [pyperf documentation](https://pyperf.readthedocs.io/en/latest/)
- [HdrHistogram design](https://github.com/HdrHistogram/HdrHistogram)
- [k6 WebSockets](https://grafana.com/docs/k6/latest/using-k6/protocols/websockets/), [NBomber WebSockets](https://nbomber.com/docs/protocols/websockets/)
- [Python time API](https://docs.python.org/3/library/time.html), [.NET Stopwatch](https://learn.microsoft.com/dotnet/api/system.diagnostics.stopwatch), [browser high precision timing](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API/High_precision_timing), [React render and commit](https://react.dev/learn/render-and-commit), [Playwright CDP](https://playwright.dev/docs/api/class-cdpsession)

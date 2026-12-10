# Python versus .NET — paired backend evaluation

**Measured pilot · 10 December 2026** · [CI execution](https://github.com/suss-jan/real-time-monitor/actions/runs/48573408991) · [Source revision](https://github.com/suss-jan/real-time-monitor/tree/aac96af215da0d07a1cdb6de6106c3c627038598) · [Raw report (JSON)](results/python-dotnet-pilot-001.json) · [Architecture, UML and interaction diagrams](../architecture/BACKEND_COMPARISON_ARCHITECTURE.md) · [Evaluation and delivery proposal](../architecture/TECHNOLOGY_EVALUATION_PROPOSAL.md)

## Executive finding

Both backends processed the same supplied WorkOrders and passed final-state validation across all three profiles. .NET's cache-update/rule/projection stage is faster; Python had lower observed process RSS and CPU. End-to-end child receipt tails are broadly similar at standard and stress rates. The current test compares implementations with equivalent base-mode functionality, not feature-identical production services and not a language-only benchmark.

## 1. Workload and generation

One Linux runner with four logical CPUs; CPython 3.12.16 / FastAPI 0.115.12 / Uvicorn 0.34.2 / native WebSocket and ASP.NET Core net10.0 / SignalR JSON (reported SDK 11.0.100; executing runtime patch not separately logged). One service at a time, alternating order. The replay is generated once per profile, then committed into separate fresh SQLite databases at the same 100 ms batch cadence. Both use 100 ms poll delay and 30 s full reconciliation. Two clients, 2 s warm-up, 8 s measurement, 2 s replay drain. See the [generation design and sequence](../architecture/BACKEND_COMPARISON_ARCHITECTURE.md#shared-source-generation-and-replay).

| Profile | Requested cap /sec | Requested cap /min | Actual committed /sec | Actual /min equivalent | Measured WorkOrders (8 s) | Final Targets |
|---|---:|---:|---:|---:|---:|---:|
| smoke | 40 | 2,400 | 40 | 2,400 | 320 | 66 |
| standard | 200 | 12,000 | 200 | 12,000 | 1,600 | 380 |
| stress | 600 | 36,000 | 599.75 | 35,985 | 4,798 | 880 |

Per-minute figures are exactly rate × 60; no one-minute run occurred. At stress, 4,798 rather than 4,800 children were committed in the measured window; both candidates received identical input. Delayed visibility and window boundaries affect counts. The generator's cap is not proof of the backend's maximum capacity. All three profiles intentionally provide more scheduled child opportunities than the generation budget, creating shortfall events; these are not representative normal-order lateness ratios.

## 2. Benchmark metric boundaries

```mermaid
flowchart LR
    W["Replay write begins<br/>monotonic timestamp t0"] --> C["SQLite transaction<br/>commit and visibility"]
    C --> P["Wait for next source poll"]
    P --> R["Source read / mapping<br/>query_ms"]
    R --> A["Cache / rules / projection<br/>apply_ms"]
    A --> Q["Enqueue and wait"]
    Q --> S["Serialization and transport"]
    S --> T["Client receives delta<br/>timestamp t1"]
    W -. "receipt latency = t1 - t0" .-> T
```

| Measurement | Start and stop | Scope |
|---|---|---|
| Receipt latency P50/P95/P99/max | Before SQLite write transaction → first received delta containing each measured child ID; monotonic clock on same host | Includes DB writes, visibility, polling, cache/rules/projection, publication, wire receive. Not browser render or alert-specific delivery |
| Source retrieval P95 (query_ms) | Immediately before Source.read / SqliteSource.Read → return of facts and proposed offsets | Transaction, clock, SQL reads and mapping. .NET queries 5 fact tables; Python queries 3. Empty metadata/quote reads still cost time |
| State processing P95 (apply_ms) | Immediately before Engine.apply / AlgoMonitoringService.Apply → return of delta | Ownership validation, state/index upserts, future quantity advancement, dirty-target selection, rule and alert lifecycle, DTO/read-model construction, dashboard aggregation, snapshot/revision. Excludes read, enqueue, JSON serialization, transport |
| Peak sampled RSS | OS /proc/PID/status VmRSS sampled during measurement (200 ms plus boundaries) | Total resident process memory (MiB), not heap or cache bytes, not absolute peak |
| CPU % one logical core | Change in process user+system CPU time / nominal 8 s × 100 | Backend process only; excludes replay writer/client process; 100% equals one core |
| Rows retrieved | Sum of source facts returned within instrumentation window | Includes Targets, schedules and WorkOrders; not just children; clock excluded |
| Revision gaps / missing children | Client revision sequence / measured child IDs not seen | Final snapshot checked separately; not complete intermediate alert transition audit |

P95 is the 95th percentile; P99 the 99th. Receipt columns report the larger percentile across the two clients, not a pooled percentile. Query and processing distributions are over polling batches, not individual WorkOrders. A 100 ms delay after each poll can dominate the end-to-end figure. Do not sum individual stage percentiles to estimate overall P95.

## 3. Results — visual comparison

### Source write to client receipt — P95

![Source write to client receipt — P95](figures/receipt-p95.svg)

Start of SQLite write transaction → first receipt of a measured child ID in a live delta; slower client percentile.

### Source write to client receipt — P99

![Source write to client receipt — P99](figures/receipt-p99.svg)

Start of SQLite write transaction → first receipt of a measured child ID in a live delta; slower client percentile.

### Incremental source retrieval and mapping — P95

![Incremental source retrieval and mapping — P95](figures/source-read-p95.svg)

Read transaction, session clock, SQL cursor queries, row retrieval and mapping, transaction commit.

### Cache update, rule evaluation and read-model projection — P95

![Cache update, rule evaluation and read-model projection — P95](figures/state-processing-p95.svg)

Batch validation → running quantities → alert evaluation → summary/detail/dashboard DTOs → snapshot and delta.

### Backend process resident memory — sampled peak

![Backend process resident memory — sampled peak](figures/memory-rss.svg)

OS resident set size (VmRSS); includes runtime, libraries, cache, web server and instrumentation.

### Backend process CPU — mean over measured window

![Backend process CPU — mean over measured window](figures/cpu-one-core.svg)

Process CPU seconds divided by nominal 8 s window, as a percentage of one logical CPU.

## 4. Numerical comparison

| Profile | Backend | Actual /s | Actual /min eq. | Receipt P50 ms | P95 ms | P99 ms | Max ms | Read/map P95 ms | Cache/rules/projection P95 ms | RSS MiB | CPU % core |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| smoke | .NET | 40 | 2,400 | 35.81 | 59.20 | 61.79 | 61.79 | 0.509 | 0.328 | 121.66 | 17.38 |
| smoke | Python | 40 | 2,400 | 39.07 | 95.99 | 102.72 | 102.72 | 0.180 | 0.453 | 46.95 | 1.50 |
| standard | .NET | 200 | 12,000 | 67.61 | 99.60 | 105.25 | 105.25 | 0.538 | 0.575 | 136.92 | 16.13 |
| standard | Python | 200 | 12,000 | 49.93 | 100.30 | 106.33 | 106.33 | 0.260 | 1.467 | 51.19 | 2.62 |
| stress | .NET | 599.75 | 35,985 | 49.88 | 106.07 | 112.94 | 112.94 | 0.858 | 1.274 | 137.33 | 20.62 |
| stress | Python | 599.75 | 35,985 | 58.45 | 108.70 | 119.12 | 119.12 | 0.419 | 3.507 | 59.86 | 5.12 |

At the highest tested rate, .NET takes 1.274 ms vs Python 3.507 ms for P95 batch processing: Python takes 2.75× as long, or .NET takes about 63.7% less time. Child receipt P95 differs by only 2.633 ms (106.072 vs 108.705). Python uses 59.86 MiB vs 137.33 MiB, a 56.4% reduction in sampled process RSS. Neither difference is a pure language effect.

### Correctness and observed delivery

| Profile | Children/backend | Targets/backend | Source facts retrieved (each backend) | Missing child IDs and revision gaps | Final state | Alert update messages / client (.NET / Python) |
|---|---:|---:|---:|---|---|---:|
| Smoke | 320 | 66 | 569 | 0 / 0 | Pass | 919 / 919 |
| Standard | 1,600 | 380 | 2,878 | 0 / 0 | Pass | 4,914 / 4,914 |
| Stress | 4,798 | 880 | 8,214 | 0 / 0 | Pass | 12,120 / 12,081 |

Final validation compares Target identity, due expected/gross generated quantities, child count, shortfall and status, open schedule-alert set and dashboard total against an independent SQL-based fixture calculation. Five Python engine unit tests passed. One .NET standard client ignored a duplicate revision. No .NET failure counters were recorded; Python does not expose equivalent failure counters yet. The stress alert-update difference is unresolved: different polling phases can group due boundaries differently; counts alone cannot prove identical transitions. No claim of exact alert-delivery parity.

## 5. Feature equivalence and memory interpretation

| Capability | .NET application | Python pilot | Comparable in pilot? |
|---|---|---|---|
| Source clock and read-only append cursor | 5 fact tables, independent offsets | 3 fact tables, independent offsets | Same 3 populated tables, different empty-query overhead |
| 100 ms polling and 30 s reconciliation | Yes | Yes | Short trials did not cross reconciliation interval |
| Parent/child/schedule identity, duplicates and correction | Typed domain records, ownership indices | Tuple records, dictionaries, ownership indices | Core behaviours present, parity not exhaustively tested |
| Running due quantities | SortedDictionary buckets | heapq + dictionary buckets | Same intended current-clock result; different data structure |
| Historical quantity lookup | Fallback summation | Not implemented | No |
| Schedule shortfall and alert lifecycle | Separate rule classes, configured thresholds | Inline base-mode rule, fixed 10 pp | Base fixture final state matched |
| Price/reference rule, quote freshness and reverse instrument index | Implemented | Not implemented | Disabled input; .NET still has related code/index work |
| Parent lifecycle and USD notional | Optional metadata; open notional not implemented | Null fields only | Base-mode only |
| Summaries, details, dashboard, revisions | Typed DTOs, immutable read-only collections | Dict/list projections, replace-on-update convention | Same core contract; no equivalent type/immutability guarantees |
| Pending generation | Yes, excludes known terminal parents | Yes, base-mode | Yes for base input |
| Publication | Bounded Channel, SignalR, retry once | Bounded asyncio.Queue, native WS, closes failed client | Success path only |
| Browser | Existing React/SignalR store, AG Grid, reconnect/resync | No compatible frontend transport adapter yet | No; benchmark clients only |
| Telemetry | OpenTelemetry, timing/counters and benchmark sampler | Basic timing capture/logs | Different overhead, failure counters not matched |
| kdb+ integration, authentication, durable alerts | Not implemented | Not implemented | Not tested |

### Why Python uses less observed RSS

- Smaller loaded service footprint is plausible: CPython/FastAPI/Uvicorn and native WebSocket versus CLR/JIT, ASP.NET Core, SignalR and OpenTelemetry. Native libraries and OS-resident pages count in RSS.
- .NET has additional quote and instrument indices, optional rule/metadata paths, stronger contracts and diagnostics. The fixture does not populate price/lifecycle data, but .NET still performs related work (notably instrument indexing and price-rule applicability checks).
- Python uses compact tuple source records, dictionaries/dataclasses and one serialized delta per broadcast. .NET uses typed records including DateTimeOffset and decimal fields, immutable projections, SignalR framing and serializer infrastructure. Object representation may help or hurt either side; no object-level allocation comparison was made.
- Runtime allocation and GC policies differ; resident memory is not allocated/live managed heap size. CPython also retains allocator arenas. The specific GC mode, committed heap, idle baseline and native memory breakdown were not collected. We cannot attribute the 77.47 MiB difference to one component.

Documentation: [Microsoft GC fundamentals](https://learn.microsoft.com/en-us/dotnet/standard/garbage-collection/fundamentals), [.NET runtime memory metrics](https://learn.microsoft.com/en-us/dotnet/core/diagnostics/built-in-metrics-runtime), [CPython 3.12 allocator](https://docs.python.org/3.12/c-api/memory.html).

### Next memory and equivalence experiment

1. Measure warmed idle RSS, then RSS delta after identical fixed cache populations (e.g. 1k, 10k, 50k Targets) with the same children/Target and clients; measure the growth slope, not just total process RSS.
2. Record .NET GC heap size/committed bytes/allocation rate/GC pause and Python traced allocations/GC statistics in separate profiling runs; instrumentation changes timing. Report RSS alongside heap and native footprint.
3. Match feature scope and telemetry; either implement missing Python capabilities or create a matched .NET base-mode slice. Use common transport for a separate compute-only benchmark; retain end-to-end stack comparison.
4. Test at least 3 repeats with warm-up, longer sustained windows, session growth, full reconciliation, bursts, fanout, exact alert transitions and alert-specific receipt latency. Confirm approved source and host before final selection.

## 6. Decision

Both are feasible for the tested slice. .NET has stronger observed state-processing headroom and compatibility with the existing frontend. Python has lower observed resource use and a smaller implementation footprint. Maintainability, operational compatibility, complete functionality and longer reliability tests remain decision gates. Do not select based only on RSS or one short trial.

[Original raw result](results/python-dotnet-pilot-001.json) is unchanged. The figures and expanded labels are derived from that report, not new measurements.

## Proposed second round

[Matched backend performance evaluation — test plan](MATCHED_BACKEND_TEST_PLAN.md): equivalent minimal candidates, four stage timings, 20/30 client sessions, common frontend, burst and steady profiles. Not yet executed.

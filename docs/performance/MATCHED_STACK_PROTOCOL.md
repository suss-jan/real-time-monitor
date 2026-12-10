# Matched three-stack performance protocol

## Comparison design

| Stack | Runtime / HTTP | Live transport |
|---|---|---|
| python-ws | CPython / FastAPI Uvicorn | JSON WebSocket |
| dotnet-ws | .NET / ASP.NET Core minimal API | JSON WebSocket |
| dotnet-signalr | Same .NET binary and monitoring engine | SignalR JSON over WebSocket |

One fixture per scenario/repetition; same seed, exact records and SHA-256. Separate database per trial, WAL + NORMAL writer synchronous mode, read-only cursor adapter; identical polling interval (100 ms default, 50 ms optional). Run sequentially to avoid competing for shared hardware. Rotate candidate order; warm up 20 s. Three repetitions, seeds 42–44. Same React + AG Grid Community 32.3.3 component, 25 ms async transaction policy and 1280×900 viewport. Record hardware/runtime versions and raw samples. A separate simultaneous source experiment can test contention but is not the primary selection benchmark.

```mermaid
flowchart LR
    F["Seeded fixture<br/>hash + exact minute-rate pacing"] --> R["Replay writer<br/>fresh WAL DB"]
    R --> S["Read-only cursor"]
    S --> E["Matched monitoring engine<br/>due heap, dirty targets, alerts"]
    E --> Q["Bounded FIFO"]
    Q --> W["Native WS or SignalR"]
    W --> C["20 or 30 clients<br/>1–2 Chromium contexts"]
    C --> V["Shared React + AG Grid DOM probe"]
```

## Workload matrix

| Profile | WorkOrders/min | Average /sec | 20 sessions | 30 sessions |
|---|---:|---:|---|---|
| Normal | 1,000 | 16.667 | T01 | T02 |
| High | 2,000 | 33.333 | T03 | T04 |
| Peak | 5,000 | 83.333 | T05 | T06 |
| Burst | 10,000 | 166.667 | T07 | T08 |

8 × 3 stacks × 3 repeats = 72 trials. One minute measured per trial. Burst warm-up/recovery at 2,000/min with 60 s measurement at 10,000/min. These are test input parameters. Report exact actual committed child count, not rounded rate.

```mermaid
sequenceDiagram
    participant D as SQLite writer
    participant S as Source reader
    participant E as Engine
    participant Q as FIFO and transport
    participant B as WebSocket receiver
    participant U as React + AG Grid
    D->>D: Commit batch, record return time
    S->>D: Read clock and incremental rows
    D-->>S: Mapped facts (T1 ends)
    S->>E: Apply (T2 starts)
    E-->>Q: Delta ready (T2 ends, T3 starts)
    Q-->>B: Wire message (T3 ends)
    B->>U: Parse and update store
    U-->>U: Async transaction / verified grid cells (T4 ends)
    U-->>U: Next frame opportunity
```

| Measure | Sample population |
|---|---|
| Source commit to mapped facts (T1) | first observed measured child ID |
| SQL retrieval and mapping | backend poll |
| Cache, rule, alert and projection (T2) | backend poll |
| Delta ready to wire receipt (T3) | client revision |
| Wire receipt to DOM commit (T4) | actually committed browser revision |
| Source commit to visible DOM | measured child correlated to a committed revision |
| Observable alert transition latency | matching open/clear net transition; visible row where sampled |
| Process CPU and RSS | backend process during measured phase |

Report P50/P95/P99/max/sample counts and worst client percentile. Do not add stage percentiles. Record missing child IDs, gaps, alert transition mismatches, final snapshot correctness, source writer lag, backend failures, queue depth, render coverage. A hybrid 30-session run consists of 29 lightweight protocol clients + one actual browser (or 28 + two). It is not 30 fully rendering browsers. Separate full browser stress and full application testing remain required.

## Implementation and local execution

[Run instructions and boundaries](../../experiments/matched-stack/README.md). The matched C# and Python engines are deliberately smaller than the reference application; native WebSocket and SignalR share the same .NET executable. Both engines use identity dictionaries, a due-time heap, current quantity totals, dirty-parent evaluation and the same projection contract. The benchmark view is common: full virtualized target row model, stable IDs, open-first sorting, verified viewport cells. Compare T4 only within this UI revision; older HTML-table results remain a distinct baseline. Existing reference branches and first pilot are unchanged.

Measurement revision 3 adds a token-protected teardown marker, structured failure evidence, actual elapsed CPU windows, periodic clock diagnostics and conservative cross-clock comparison filtering. See the measurement specification. The single-file smoke runs the focused tests before parity and one three-stack replay; full mode remains 36 trials at 30 sessions.

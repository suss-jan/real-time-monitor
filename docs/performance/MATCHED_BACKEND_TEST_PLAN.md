# Matched backend performance evaluation — proposed second round

**Status: test design, not measured results.** See [first paired pilot](PYTHON_DOTNET_COMPARISON.md) and [as-built comparison UML](../architecture/BACKEND_COMPARISON_ARCHITECTURE.md). Preserve the existing implementation and raw reports. Build isolated feature-matched candidates for the second round; do not modify the reference application simply to improve a benchmark score.

## 1. Objectives and scope

Compare two separately hosted implementations using matched business semantics, state retention, transport, frontend and measurement boundaries. Measure source-to-backend, business processing, backend-to-client and browser rendering separately and jointly. A language/algorithm microbenchmark and a realistic application-stack test answer different questions; report them separately.

```mermaid
flowchart LR
    F["One deterministic fixture<br/>identical batches and source time"] --> D["SQLite source<br/>fresh DB per trial"]
    D --> I["Read-only incremental cursor"]
    I --> C["State cache<br/>due quantities + ownership"]
    C --> R["Schedule-shortfall evaluation<br/>alert lifecycle"]
    R --> P["Identical projections<br/>snapshot + delta"]
    P --> Q["Bounded FIFO"]
    Q --> W["Native WebSocket JSON"]
    W --> B["Common React alert view<br/>same component and row update policy"]
    B --> V["DOM commit / frame observation"]
```

Use ASP.NET Core minimal host and FastAPI/Uvicorn, one process and one ingestion writer per candidate. Use the same three populated source tables, rowid cursor contract, source clock, configurable polling and reconciliation, same validation, correction and duplicate handling, running expected/generated quantities, dirty Target semantics, shortfall threshold, open/clear lifecycle, same JSON payload fields and detail policy, and bounded publication. Common frontend uses native WebSocket, HTTP initial snapshot, revision validation and resync.

**Remove from both candidates in matched mode:** optional price and lifecycle enrichment, unused query paths, unrelated dashboard metrics, framework-specific transport envelopes, non-essential exporters. Use equivalent minimal timing/counter instrumentation. Keep the full reference application separately; evaluate its production transport, richer diagnostics and complete business requirements in a separate end-to-end test.

Retain meaningful work: no fake rule evaluation, no disabled alerts, no dropping updates for faster timings, no unbounded queue, no mismatched payload sizes or history retention. Keep minimal investigation context; for a separate payload design experiment use summary/alert deltas and HTTP on-demand full detail in both candidates.

## 2. Workload matrix

These are configurable benchmark inputs, not statements of actual business traffic. Rates below denote WorkOrders committed per minute, not parent arrivals or total rows.

| Case | Offered WorkOrders/min | Average /sec | Live sessions | Suggested steady measurement |
|---|---:|---:|---|---|
| R1 | 1,000 | 16.667 | 20, 30 | ≥60 s |
| R2 | 2,000 | 33.333 | 20, 30 | ≥60 s |
| R3 | 5,000 | 83.333 | 20, 30 | ≥60 s |
| R4 | 10,000 | 166.667 | 20, 30 | 60 s burst, from and back to R2 |

Eight cells per candidate. Run at least three paired repeats per cell, with controlled warm-up, stable cache population, replay drain and alternating candidate order. Add extended soak and growing-cache tests. One minute at each rate is a minimum proposed measurement duration, not a claim of sustained performance.

Use integer cumulative allocation floor(rate_per_minute × elapsed_ms / 60000) minus previous allocation. Do not round 16.667 to 17/s. Generate enough eligible children to achieve the offered fixture, while controlling the shortfall rate independently; test balanced and exception-heavy variants. Report actual committed counts, source facts, parent counts, alert changes, writer lag, queue depth and drain. The offered rate must not be confused with an observed maximum sustainable backend rate.

## 3. Client session model

A session is one connected, independently consuming frontend client, not an HTTP request.

- Primary fanout run: 20 or 30 total connected clients, e.g. 2 active instrumented Chromium pages plus 18 or 28 identical-protocol clients. Report rendering sample count separately and never call this 30 rendering browsers.
- Dedicated browser stress run: 20 or 30 independent browser contexts/pages, preferably separate client host resources. Verify all connections ready, background-tab visibility and animation-frame throttling. Report actual active pages, dropped frames, client CPU/memory and client host saturation. Do not assume a 4-core CI runner can host 30 fully rendering pages without becoming the bottleneck.
- Use one common React UI, production build, fixed viewport, same update batching, fixed visible row/alert test and stable IDs. Capture frontend receive, React commit/visible DOM, and next-frame opportunity. A DOM or animation-frame timestamp is not a guaranteed physical pixel paint; label precisely.
- A full application UX test remains separate from the common benchmark UI. Include order drill-down and alert investigation scenarios there.

## 4. Measurement contract

```mermaid
sequenceDiagram
    participant D as Replay writer / SQLite
    participant I as Source adapter
    participant E as Monitoring engine
    participant P as Publisher
    participant B as Browser transport
    participant U as React / DOM
    D->>D: t0 before commit; t1 after commit
    I->>D: Read transaction (t2)
    D-->>I: Mapped batch (t3)
    I->>E: Apply begins (t4)
    E-->>P: Delta ready (t5)
    P->>P: Queue, serialization, send (t6)
    P-->>B: Message received (t7)
    B->>U: Parse, store, schedule update
    U-->>U: Matching visible DOM committed (t8)
    U-->>U: Next frame opportunity (t9)
```

| Metric | Boundary | Notes |
|---|---|---|
| Source visibility to backend | t3 − t1 | Includes polling wait, SQL and mapping; per fact ID. Commit completion timestamp is an approximation, retain t0 and t1; a reader can observe commit before writer returns |
| Source query | t3 − t2 | Per poll; report incremental and full reconciliation separately |
| Backend calculation | t5 − t4 | Per accepted batch; validate, update cache and due quantities, evaluate rules, project DTOs; no transport |
| Backend to frontend receipt | t7 − t5 | Per delta/client, includes queue wait and serialization/transport |
| Frontend render | t8 − t7 | Per observed visible revision or alert marker; includes parse/store and React update; measure frame opportunity t9 separately |
| End-to-end | t8 − t0 and t8 − t1 | Report both write-start and approximate post-commit-to-DOM latency |
| Alert-specific | First expected breach becomes observable → matching alert received / visible | Oracle needs input/clock semantics and a defined transition identity; not inferred from child receipt |

Record exact correlation keys: session, source batch/child ID, revision, Target ID and rule ID/state for alert observations. Monotonic clocks for local durations; same-host calibrated epoch timestamps for cross-process/browser boundaries; clock synchronization/offset error if hosts differ. Reject or explicitly flag timing samples invalidated by clock error. Report P50/P95/P99/max and sample counts, per client and worst client. Do not sum percentiles from different populations.

Report CPU seconds/% of one logical core, warmed idle RSS, peak sampled RSS, memory delta/growth slope, allocations and GC in diagnostic runs, queue occupancy, bytes and payload counts, missing records, duplicate revisions, unexplained gaps, expected alert transitions, final state against independent oracle. Match instrumentation and sampling cadence. Record runtime/host versions and fixture hash.

## 5. Source and run isolation

Use the same serialized fixture, source clock, order/schedule/child IDs, release pacing and test configuration for each candidate. Replay to a fresh isolated database on the same machine, one backend at a time, alternating A/B and B/A across repeats. This is preferable to running both candidates on the same machine concurrently, which confounds CPU, memory and database contention.

For a supplementary simultaneous-source experiment, use a single append-only DB with two read-only adapters and independent cursors, and preferably resource-isolated equal hosts or CPU allocations. Label shared DB/host contention as a distinct workload. No comparison between a sequential and a simultaneous measurement without noting the difference.

## 6. Acceptance gates and reporting

- Offered versus actual committed rate reported; missing child IDs and unexplained revision gaps zero; final snapshot matches oracle.
- Validate intermediate alert state transitions under specified observation timing and poll semantics; do not equate counts of changed alert values with transition correctness.
- Measure actual alert detection and delivery, not merely first child receipt. Agree numeric targets before declaring acceptance.
- Compare only matched trials; no runtime recommendation based on a failed correctness gate or missing instrumentation.
- Report selected profile, duration, concurrency, browser count, payload shape and all measurements with units. Keep previous pilot results unchanged.
- Record any source writer lag, client-side bottleneck, GC spike, queue saturation or recovery. Separate normal, exception-heavy, burst and soak findings.

Proposed decision: implement matched lightweight candidates and common UI/harness before the next test. No new measurements are represented by this plan.
